"""东南亚官方与公共宏观统计抓取层。

所有接口均为确定性数据：Python 只解析、换算与缓存，不让 LLM 推导数字。
网络失败时返回空结构；汇总入口会用 `.cache/asean-stats-last.json` 兜底。
"""

from __future__ import annotations

import csv
import gzip
import io
import json
import logging
import math
import re
import urllib.request
from calendar import monthrange
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta, timezone

from . import config

log = logging.getLogger(__name__)

UA = "Mozilla/5.0 (compatible; HotelRadarBot/0.1; +https://hotel.acity.me)"
HTTP_TIMEOUT = 12.0
CACHE_NAME = "asean-stats-last.json"
BIS_CBPOL_URL = "https://stats.bis.org/api/v1/data/WS_CBPOL/M.ID+PH+MY+TH?lastNObservations=3&format=csv"
FRANKFURTER_RANGE = "https://api.frankfurter.dev/v1/{start}..{end}?base=USD&symbols={symbols}"
CURRENCY_API_DATE = "https://{date}.currency-api.pages.dev/v1/currencies/usd.json"
WORLD_BANK_GDP_URL = "https://api.worldbank.org/v2/country/IDN;MYS;THA;VNM;SGP;PHL/indicator/NY.GDP.MKTP.KD.ZG?format=json&mrv=2"
DOSM_ARRIVALS_URL = "https://api.data.gov.my/data-catalogue?id=arrivals&filter=ALL@country&sort=-date&limit={limit}"
SINGAPORE_HOTEL_URL = "https://data.gov.sg/api/action/datastore_search?resource_id=d_a728577abbe4ff3f3409b9129be28a53&limit=20"

POLICY_META = {
    "ID": {"iso": "IDN", "country_zh": "印度尼西亚", "central_bank": "印尼央行（BI）", "rate_name": "BI-Rate"},
    "PH": {"iso": "PHL", "country_zh": "菲律宾", "central_bank": "菲律宾央行（BSP）", "rate_name": "Target RRP"},
    "MY": {"iso": "MYS", "country_zh": "马来西亚", "central_bank": "马来西亚国家银行（BNM）", "rate_name": "OPR"},
    "TH": {"iso": "THA", "country_zh": "泰国", "central_bank": "泰国央行（BOT）", "rate_name": "Policy Rate"},
}
COUNTRY_ZH = {"IDN": "印度尼西亚", "MYS": "马来西亚", "THA": "泰国", "VNM": "越南", "SGP": "新加坡", "PHL": "菲律宾"}
GDP_COUNTRY_ORDER = tuple(COUNTRY_ZH)
FX_HISTORY_CODES = ("THB", "SGD", "MYR", "IDR", "PHP", "CNY")
STAT_KEYS = ("policy_rates", "fx_history", "gdp_growth", "malaysia_arrivals", "singapore_hotel_stats")

# --- HTTP 与通用解析 ---------------------------------------------------------

def _http_text(url: str, timeout: float = HTTP_TIMEOUT) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json, text/csv, */*"})
    with urllib.request.urlopen(request, timeout=min(float(timeout), HTTP_TIMEOUT)) as response:
        raw = response.read(4 * 1024 * 1024)
        encoding = (response.headers.get("Content-Encoding") or "").lower()
    if encoding == "gzip":
        try:
            raw = gzip.decompress(raw)
        except OSError:
            pass
    return raw.decode("utf-8", errors="replace")

def _http_json(url: str, timeout: float = HTTP_TIMEOUT):
    return json.loads(_http_text(url, timeout))

def _parse_float(value) -> float | None:
    try:
        number = float(str(value).strip())
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None

def _round_rate(value: float) -> float:
    return round(value, 2) if abs(value) >= 100 else round(value, 4)

def _clean_number(value):
    number = _parse_float(value)
    if number is None:
        return None
    return int(number) if number.is_integer() else round(number, 4)

def _bounded_int(value, default: int, low: int, high: int) -> int:
    try:
        number = int(value or default)
    except (TypeError, ValueError):
        number = default
    return max(low, min(number, high))

def _utc_moment(now: datetime | None) -> datetime:
    moment = now or config.utc_now()
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc)

def _month_end(period: str) -> str:
    try:
        year, month = (int(part) for part in period.split("-", 1))
        return date(year, month, monthrange(year, month)[1]).isoformat()
    except (TypeError, ValueError):
        return period

# --- BIS 政策利率 -------------------------------------------------------------

def _policy_note(change_bps: int | None) -> str:
    if change_bps is None:
        return "BIS 月末口径，前值不足，暂无法判断最近变动"
    if change_bps > 0:
        return f"BIS 月末口径显示最近一期上调 {change_bps} bps，本地融资成本边际抬升"
    if change_bps < 0:
        return f"BIS 月末口径显示最近一期下调 {abs(change_bps)} bps，本地融资环境边际宽松"
    return "BIS 月末口径显示最近一期利率持平，本地融资成本锚保持稳定"


def _load_policy_overrides() -> list[dict]:
    path = config.INDUSTRY_DIR / "policy_rate_overrides.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    items = payload.get("items") if isinstance(payload, dict) else None
    return [row for row in items or [] if isinstance(row, dict) and row.get("iso")]


def _apply_policy_overrides(rows: list[dict], overrides: list[dict]) -> list[dict]:
    """用最新央行决议覆盖 BIS 月末快照；决议早于观察期时保留 BIS。"""
    by_iso = {str(row.get("iso") or "").upper(): row for row in rows}
    for override in overrides:
        iso = str(override.get("iso") or "").upper()
        row = by_iso.get(iso)
        if row is None:
            continue
        decision = str(override.get("decision_date") or "")[:10]
        observed = str(row.get("observation_end_date") or "")[:10]
        if decision and observed and decision <= observed:
            continue
        row.update({key: value for key, value in override.items() if key != "iso"})
    return rows


def fetch_policy_rates(now: datetime | None = None) -> list[dict]:
    """抓取印尼、菲律宾、马来西亚、泰国央行政策利率（BIS CBPOL）。"""
    try:
        observations: dict[str, list[tuple[str, float]]] = {}
        for row in csv.DictReader(io.StringIO(_http_text(BIS_CBPOL_URL))):
            area = (row.get("REF_AREA") or "").strip().upper()
            period = (row.get("TIME_PERIOD") or "").strip()
            value = _parse_float(row.get("OBS_VALUE"))
            if area in POLICY_META and re.fullmatch(r"\d{4}-\d{2}", period) and value is not None:
                observations.setdefault(area, []).append((period, value))

        output: list[dict] = []
        for area in ("ID", "PH", "MY", "TH"):
            points = sorted(observations.get(area, []))
            if not points:
                continue
            period, rate = points[-1]
            previous = points[-2][1] if len(points) > 1 else None
            change_bps = int(round((rate - previous) * 100)) if previous is not None else None
            stance = "hold" if not change_bps else ("tightening" if change_bps > 0 else "easing")
            meta = POLICY_META[area]
            output.append({
                "iso": meta["iso"], "country_zh": meta["country_zh"], "central_bank": meta["central_bank"],
                "rate_name": meta["rate_name"], "rate_pct": round(rate, 2),
                "prev_rate_pct": round(previous, 2) if previous is not None else None,
                "change_bps": change_bps, "decision_date": None, "rate_month": period,
                "observation_end_date": _month_end(period), "next_meeting_date": None,
                "stance": stance, "source": "BIS / 各国央行", "note": _policy_note(change_bps),
            })
        return _apply_policy_overrides(output, _load_policy_overrides())
    except Exception as exc:  # noqa: BLE001
        log.warning("BIS 政策利率不可得：%s", exc)
        return []

# --- 90 日汇率历史 -------------------------------------------------------------

def _parse_frankfurter_history(payload: dict) -> dict[str, list[dict]]:
    rates_by_date = payload.get("rates") if isinstance(payload, dict) else None
    if not isinstance(rates_by_date, dict):
        return {}
    series: dict[str, list[dict]] = {code: [] for code in FX_HISTORY_CODES}
    for day in sorted(str(key) for key in rates_by_date):
        row = rates_by_date.get(day)
        if not isinstance(row, dict):
            continue
        cny = _parse_float(row.get("CNY"))
        if cny is None or cny <= 0:
            continue
        for code in FX_HISTORY_CODES:
            rate = _parse_float(row.get(code))
            if rate is not None and rate > 0:
                series[code].append({"date": day, "usd_rate": _round_rate(rate), "cny_to_local": _round_rate(rate / cny)})
    return {code: rows for code, rows in series.items() if rows}

def _sample_dates(start: date, end: date, step_days: int = 5) -> list[date]:
    days: list[date] = []
    cursor = start
    while cursor <= end:
        days.append(cursor)
        cursor += timedelta(days=step_days)
    if end not in days:
        days.append(end)
    return days

def _vnd_point(day: date) -> dict | None:
    try:
        payload = _http_json(CURRENCY_API_DATE.format(date=day.isoformat()), timeout=6.0)
        rates = payload.get("usd") if isinstance(payload, dict) else {}
        vnd = _parse_float(rates.get("vnd")) if isinstance(rates, dict) else None
        cny = _parse_float(rates.get("cny")) if isinstance(rates, dict) else None
        if vnd is None or cny is None or vnd <= 0 or cny <= 0:
            return None
        return {"date": day.isoformat(), "usd_rate": _round_rate(vnd), "cny_to_local": _round_rate(vnd / cny)}
    except Exception:  # noqa: BLE001 - 单日缺数据可跳过
        return None

def _fetch_vnd_history(start: date, end: date) -> list[dict]:
    try:
        with ThreadPoolExecutor(max_workers=4) as pool:
            points = list(pool.map(_vnd_point, _sample_dates(start, end)))
    except Exception as exc:  # noqa: BLE001
        log.warning("越南盾历史汇率补充不可得：%s", exc)
        return []
    return sorted((point for point in points if point), key=lambda row: row["date"])

def fetch_fx_history(now: datetime | None = None, days: int = 90) -> dict:
    """抓取近 N 日 USD 基准汇率，并确定性换算 1 CNY 兑当地货币。"""
    moment = _utc_moment(now)
    window = _bounded_int(days, 90, 7, 365)
    end = moment.date()
    start = end - timedelta(days=window)
    series: dict[str, list[dict]] = {}
    try:
        symbols = ",".join(FX_HISTORY_CODES)
        url = FRANKFURTER_RANGE.format(start=start.isoformat(), end=end.isoformat(), symbols=symbols)
        series = _parse_frankfurter_history(_http_json(url))
    except Exception as exc:  # noqa: BLE001
        log.warning("Frankfurter 汇率历史不可得：%s", exc)

    # Frankfurter（ECB 口径）不覆盖越南盾；用同日快照源按 5 日采样补齐。
    vnd_rows = _fetch_vnd_history(start, end)
    if vnd_rows:
        series["VND"] = vnd_rows
    return {"base": "USD", "window_days": window, "series": series}

# --- World Bank GDP -------------------------------------------------------------

def fetch_gdp_growth() -> list[dict]:
    """抓取六国最近两个年度实际 GDP 增速（World Bank NY.GDP.MKTP.KD.ZG）。"""
    try:
        payload = _http_json(WORLD_BANK_GDP_URL)
        rows = payload[1] if isinstance(payload, list) and len(payload) > 1 else []
        grouped: dict[str, list[tuple[int, float]]] = {}
        for row in rows if isinstance(rows, list) else []:
            if not isinstance(row, dict):
                continue
            iso = str(row.get("countryiso3code") or "").upper()
            value = _parse_float(row.get("value"))
            try:
                year = int(row.get("date"))
            except (TypeError, ValueError):
                continue
            if iso in COUNTRY_ZH and value is not None:
                grouped.setdefault(iso, []).append((year, value))

        output: list[dict] = []
        for iso in GDP_COUNTRY_ORDER:
            points = sorted(grouped.get(iso, []), reverse=True)
            if not points:
                continue
            year, latest = points[0]
            previous_year, previous = points[1] if len(points) > 1 else (None, None)
            output.append({
                "iso": iso, "country_zh": COUNTRY_ZH[iso], "actual_year": year,
                "actual_latest_pct": round(latest, 2), f"actual_{year}_pct": round(latest, 2),
                "previous_year": previous_year, "previous_pct": round(previous, 2) if previous is not None else None,
                "forecast_2026_pct": None, "forecast_2027_pct": None, "source": "World Bank",
            })
        return output
    except Exception as exc:  # noqa: BLE001
        log.warning("World Bank GDP 增速不可得：%s", exc)
        return []

# --- 马来西亚入境与新加坡酒店统计 -------------------------------------------------

def fetch_malaysia_arrivals(limit: int = 12) -> list[dict]:
    """抓取 DOSM 马来西亚月度入境总人次。"""
    count = _bounded_int(limit, 12, 1, 120)
    try:
        payload = _http_json(DOSM_ARRIVALS_URL.format(limit=count))
        rows = (payload.get("data") or payload.get("results") or []) if isinstance(payload, dict) else payload
        output: list[dict] = []
        seen: set[str] = set()
        for row in rows if isinstance(rows, list) else []:
            if not isinstance(row, dict):
                continue
            month = str(row.get("date") or "")[:7]
            arrivals = _parse_float(row.get("arrivals"))
            if not re.fullmatch(r"\d{4}-\d{2}", month) or arrivals is None or month in seen:
                continue
            seen.add(month)
            output.append({"month": month, "arrivals": int(round(arrivals)), "source": "DOSM Malaysia"})
        return sorted(output, key=lambda item: item["month"], reverse=True)[:count]
    except Exception as exc:  # noqa: BLE001
        log.warning("DOSM 马来西亚入境数据不可得：%s", exc)
        return []

SG_SERIES_KEYS = {
    "number of gazetted hotels (at end year)": "gazetted_hotels",
    "average occupancy rate": "occupancy_pct",
    "available room nights": "available_room_nights",
    "average room rate": "adr",
    "room revenue": "room_revenue",
}

def _series_key(name: str) -> str:
    normalized = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
    return SG_SERIES_KEYS.get(name.lower(), normalized or "series")

def fetch_singapore_hotel_stats(limit: int = 12) -> list[dict]:
    """抓取 data.gov.sg 酒店年度宽表，并转成按年份排列的指标行。"""
    count = _bounded_int(limit, 12, 1, 40)
    try:
        payload = _http_json(SINGAPORE_HOTEL_URL)
        records = ((payload.get("result") or {}).get("records") or []) if isinstance(payload, dict) else []
        by_year: dict[int, dict] = {}
        for record in records:
            if not isinstance(record, dict):
                continue
            name = str(record.get("DataSeries") or record.get("data_series") or "").strip()
            if not name:
                continue
            metric_key = _series_key(name)
            for key, raw in record.items():
                value = _clean_number(raw)
                if re.fullmatch(r"\d{4}", str(key)) and value is not None:
                    year = int(key)
                    row = by_year.setdefault(year, {"period": str(year), "year": year})
                    row[metric_key] = value
        years = sorted(by_year, reverse=True)[:count]
        output = []
        for year in reversed(years):
            row = by_year[year]
            row["source"] = "data.gov.sg / Singapore Tourism Board"
            output.append(row)
        return output
    except Exception as exc:  # noqa: BLE001
        log.warning("新加坡酒店统计不可得：%s", exc)
        return []

# --- 汇总与缓存 -------------------------------------------------------------------

def _cache_path():
    return config.CACHE_DIR / CACHE_NAME

def _read_cache() -> dict | None:
    try:
        with _cache_path().open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
    except (OSError, ValueError):
        return None
    return payload if isinstance(payload, dict) and any(_has_content(key, payload.get(key)) for key in STAT_KEYS) else None

def _write_cache(payload: dict) -> None:
    try:
        config.ensure_dirs()
        tmp = _cache_path().with_suffix(".tmp")
        with tmp.open("w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False)
        tmp.replace(_cache_path())
    except (OSError, TypeError, ValueError) as exc:
        log.warning("ASEAN 官方统计缓存写入失败：%s", exc)

def _has_content(key: str, value) -> bool:
    return (isinstance(value, dict) and bool(value.get("series"))) if key == "fx_history" else bool(value)

def fetch_asean_official_stats(now: datetime | None = None) -> dict:
    """并发抓取官方统计；任一成功即刷新缓存，全失败则读取上一份缓存。"""
    moment = _utc_moment(now)
    payload = {
        "asof": moment.strftime("%Y-%m-%dT%H:%M:%SZ"), "policy_rates": [], "fx_history": {},
        "gdp_growth": [], "malaysia_arrivals": [], "singapore_hotel_stats": [],
    }
    fetchers = {
        "policy_rates": lambda: fetch_policy_rates(moment), "fx_history": lambda: fetch_fx_history(moment),
        "gdp_growth": fetch_gdp_growth, "malaysia_arrivals": fetch_malaysia_arrivals,
        "singapore_hotel_stats": fetch_singapore_hotel_stats,
    }
    try:
        with ThreadPoolExecutor(max_workers=len(fetchers)) as pool:
            futures = {pool.submit(fn): key for key, fn in fetchers.items()}
            for future in as_completed(futures):
                key = futures[future]
                try:
                    value = future.result()
                    payload[key] = {} if key == "fx_history" and isinstance(value, dict) and not value.get("series") else value
                except Exception as exc:  # noqa: BLE001
                    log.warning("ASEAN 统计子任务 %s 失败：%s", key, exc)
    except Exception as exc:  # noqa: BLE001
        log.warning("ASEAN 官方统计并发抓取异常：%s", exc)

    fresh = any(_has_content(key, payload.get(key)) for key in STAT_KEYS)
    cached = _read_cache()
    if not fresh:
        if cached:
            log.warning("ASEAN 官方统计全部失败，使用缓存兜底")
            return cached
        return payload
    if cached:
        for key in STAT_KEYS:
            if not _has_content(key, payload.get(key)) and _has_content(key, cached.get(key)):
                payload[key] = cached[key]
    _write_cache(payload)
    return payload
