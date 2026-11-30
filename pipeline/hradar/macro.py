"""确定性宏观数据：东南亚汇率与布伦特原油参考价。

口径（全部在本模块算好，LLM 不参与任何数字推导）：
- usd_rate：1 美元兑当地货币，Frankfurter（ECB 参考价）优先，缺币种用 open.er-api 补。
- change_7d_pct：当地货币对美元的 7 日升贬幅，正=走强、负=走弱。
- cny_to_local：1 元人民币兑当地货币 = usd_rate_local / usd_rate_cny。

网络不可用时只降级字段，不抛异常；上一份成功结果会落盘到 .cache 供兜底。
"""

from __future__ import annotations

import gzip
import json
import logging
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from . import asean_stats, config, industry

log = logging.getLogger(__name__)

UA = "Mozilla/5.0 (compatible; HotelRadarBot/0.1; +https://hotel.acity.me)"
FX_CODES = ("THB", "SGD", "MYR", "IDR", "VND", "PHP", "CNY")
FX_NAMES = {
    "THB": "泰铢",
    "SGD": "新加坡元",
    "MYR": "林吉特",
    "IDR": "印尼盾",
    "VND": "越南盾",
    "PHP": "菲律宾比索",
    "CNY": "人民币",
}
CACHE_NAME = "macro-last.json"
HTTP_TIMEOUT = 12.0

FRANKFURTER_LATEST = "https://api.frankfurter.dev/v1/latest"
FRANKFURTER_DATE = "https://api.frankfurter.dev/v1/{date}"
ER_API_LATEST = "https://open.er-api.com/v6/latest/USD"
CURRENCY_API_DATE = "https://{date}.currency-api.pages.dev/v1/currencies/usd.json"
FRED_BRENT = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DCOILBRENTEU&cosd={start}"
YAHOO_BRENT = "https://query1.finance.yahoo.com/v8/finance/chart/BZ=F?range=5d&interval=1d"
FRED_US10Y = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS10&cosd={start}"
YAHOO_US10Y = "https://query1.finance.yahoo.com/v8/finance/chart/%5ETNX?range=5d&interval=1d"


# --- HTTP -------------------------------------------------------------------

def _http_text(url: str, timeout: float = HTTP_TIMEOUT) -> str:
    request = urllib.request.Request(
        url, headers={"User-Agent": UA, "Accept": "application/json, text/csv, */*"}
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        raw = response.read(4 * 1024 * 1024)
        encoding = (response.headers.get("Content-Encoding") or "").lower()
    if encoding == "gzip":
        try:
            raw = gzip.decompress(raw)
        except OSError:
            pass
    return raw.decode("utf-8", errors="replace")


def _http_json(url: str, timeout: float = HTTP_TIMEOUT) -> dict:
    payload = json.loads(_http_text(url, timeout))
    return payload if isinstance(payload, dict) else {}


# --- 汇率 -------------------------------------------------------------------

def _round_rate(value: float) -> float:
    return round(value, 2) if abs(value) >= 100 else round(value, 4)


def _fetch_rates(now: datetime) -> tuple[dict[str, float], dict[str, float]]:
    """返回 (今日 USD→local 汇率, 7 天前 USD→local 汇率)。"""
    symbols = ",".join(FX_CODES)
    today: dict[str, float] = {}
    week_ago: dict[str, float] = {}
    try:
        payload = _http_json(f"{FRANKFURTER_LATEST}?base=USD&symbols={symbols}")
        today.update({str(k).upper(): float(v) for k, v in (payload.get("rates") or {}).items()})
    except Exception as exc:  # noqa: BLE001
        log.warning("frankfurter 最新汇率不可得：%s", exc)

    past = (now.date() - timedelta(days=7)).isoformat()
    try:
        payload = _http_json(f"{FRANKFURTER_DATE.format(date=past)}?base=USD&symbols={symbols}")
        week_ago.update({str(k).upper(): float(v) for k, v in (payload.get("rates") or {}).items()})
    except Exception as exc:  # noqa: BLE001
        log.warning("frankfurter 历史汇率不可得：%s", exc)

    missing = [code for code in FX_CODES if code not in today]
    if missing:
        try:
            payload = _http_json(ER_API_LATEST)
            rates = payload.get("rates") or {}
            for code in missing:
                if code in rates:
                    today[code] = float(rates[code])
        except Exception as exc:  # noqa: BLE001
            log.warning("open.er-api 兜底不可得：%s", exc)

    # Frankfurter 不覆盖越南盾等币种，7 日前汇率用免费日更接口补
    missing_prev = [code for code in FX_CODES if code in today and code not in week_ago]
    if missing_prev:
        try:
            payload = _http_json(CURRENCY_API_DATE.format(date=past))
            rates = payload.get("usd") or {}
            for code in missing_prev:
                value = rates.get(code.lower())
                if isinstance(value, (int, float)) and value > 0:
                    week_ago[code] = float(value)
        except Exception as exc:  # noqa: BLE001
            log.warning("7 日前汇率兜底不可得：%s", exc)
    return today, week_ago


def _fx_note(name: str, code: str, change: float | None) -> str:
    if code == "CNY":
        return "人民币计价基准货币"
    if change is None:
        return f"{name}近7日汇率变动数据暂缺"
    if abs(change) < 0.3:
        return f"{name}近7日对美元基本持平"
    if change < 0:
        return f"{name}近7日对美元走弱{abs(change):.2f}%，中国客源换汇成本小幅下降"
    return f"{name}近7日对美元走强{change:.2f}%，中国客源换汇成本上升"


def _currency_meta(taxonomy: dict) -> dict[str, dict]:
    meta: dict[str, dict] = {}
    for country in taxonomy.get("countries", []):
        currency = str(country.get("currency") or "").upper()
        if currency and currency not in meta:
            meta[currency] = country
    return meta


def _build_fx(
    today: dict[str, float], week_ago: dict[str, float], taxonomy: dict
) -> list[dict]:
    meta = _currency_meta(taxonomy)
    pivot = today.get("CNY")
    rows: list[dict] = []
    for code in FX_CODES:
        rate = today.get(code)
        if not rate or rate <= 0:
            continue
        country = meta.get(code, {})
        previous = week_ago.get(code)
        change = round((previous / rate - 1.0) * 100.0, 2) if previous else None
        name = FX_NAMES.get(code) or str(country.get("name_zh") or code)
        rows.append(
            {
                "code": code,
                "name": name,
                "country_iso": country.get("iso"),
                "country_zh": country.get("name_zh"),
                "usd_rate": _round_rate(rate),
                "cny_to_local": _round_rate(rate / pivot) if pivot else None,
                "change_7d_pct": change,
                "note": _fx_note(name, code, change),
            }
        )
    return rows


# --- 原油与融资利率锚 ---------------------------------------------------------

def _fred_series(url_tpl: str, now: datetime, *, pct_change: bool = True) -> dict | None:
    start = (now.date() - timedelta(days=20)).isoformat()
    text = _http_text(url_tpl.format(start=start))
    rows: list[tuple[str, float]] = []
    for line in text.splitlines()[1:]:
        parts = line.strip().split(",")
        if len(parts) != 2:
            continue
        try:
            rows.append((parts[0], float(parts[1])))
        except ValueError:
            continue
    if not rows:
        return None
    last_date, last_val = rows[-1]
    previous = rows[-2][1] if len(rows) > 1 else None
    if previous is None:
        change = None
    elif pct_change:
        change = round((last_val / previous - 1.0) * 100.0, 2)
    else:
        change = round(last_val - previous, 2)
    return {"price": round(last_val, 2), "change_pct": change, "asof": last_date}


def _yahoo_quote(url: str, *, pct_change: bool = True) -> dict | None:
    payload = _http_json(url)
    result = ((payload.get("chart") or {}).get("result") or [{}])[0]
    meta = result.get("meta") or {}
    price = meta.get("regularMarketPrice")
    if not isinstance(price, (int, float)):
        return None
    previous = meta.get("chartPreviousClose") or meta.get("previousClose")
    if not isinstance(previous, (int, float)) or previous == 0:
        change = None
    elif pct_change:
        change = round((price / previous - 1.0) * 100.0, 2)
    else:
        change = round(float(price) - float(previous), 2)
    stamp = meta.get("regularMarketTime")
    asof = (
        datetime.fromtimestamp(stamp, tz=timezone.utc).strftime("%Y-%m-%d")
        if isinstance(stamp, (int, float))
        else None
    )
    return {"price": round(float(price), 2), "change_pct": change, "asof": asof}


def _brent_from_fred(now: datetime) -> dict | None:
    return _fred_series(FRED_BRENT, now, pct_change=True)


def _brent_from_yahoo() -> dict | None:
    return _yahoo_quote(YAHOO_BRENT, pct_change=True)


def _us10y_quote(now: datetime) -> tuple[dict | None, str]:
    for label, fn in (
        ("FRED 国债收益率", lambda: _fred_series(FRED_US10Y, now, pct_change=False)),
        ("市场参考", lambda: _yahoo_quote(YAHOO_US10Y, pct_change=False)),
    ):
        try:
            q = fn()
        except Exception as exc:  # noqa: BLE001
            log.warning("美债10Y（%s）不可得：%s", label, exc)
            q = None
        if q:
            return q, label
    return None, ""


def _build_commodities(now: datetime) -> list[dict]:
    quote: dict | None = None
    source_label = ""
    attempts = (
        ("FRED 现货", lambda: _brent_from_fred(now)),
        ("期货近月", _brent_from_yahoo),
    )
    for label, fetcher in attempts:
        try:
            quote = fetcher()
        except Exception as exc:  # noqa: BLE001
            log.warning("布伦特原油（%s）不可得：%s", label, exc)
            quote = None
        if quote:
            source_label = label
            break
    items: list[dict] = []
    if not quote:
        items.append(
            {
                "code": "BRENT",
                "name": "布伦特原油",
                "price": None,
                "unit": "美元/桶",
                "change_pct": None,
                "note": "原油数据暂不可得，航油成本请参考公开报价",
            }
        )
    else:
        change = quote.get("change_pct")
        stamp = quote.get("asof") or now.strftime("%Y-%m-%d")
        change_text = f"，日变动{change:+.2f}%" if isinstance(change, (int, float)) else ""
        items.append(
            {
                "code": "BRENT",
                "name": "布伦特原油",
                "price": quote.get("price"),
                "unit": "美元/桶",
                "change_pct": change,
                "note": f"{source_label} {stamp} 报 {quote.get('price')} 美元/桶{change_text}，航油与机票成本参考",
            }
        )

    us10y, y_label = _us10y_quote(now)
    if us10y and us10y.get("price") is not None:
        chg = us10y.get("change_pct")
        stamp = us10y.get("asof") or now.strftime("%Y-%m-%d")
        chg_txt = f"，较前值 {chg:+.2f} pct" if isinstance(chg, (int, float)) else ""
        items.append(
            {
                "code": "US10Y",
                "name": "美债10Y收益率",
                "price": us10y.get("price"),
                "unit": "%",
                "change_pct": chg,
                "note": f"{y_label} {stamp} 报 {us10y.get('price')}%{chg_txt}，美元酒店开发融资与资产 Cap Rate 锚",
            }
        )
    return items


# --- 缓存 -------------------------------------------------------------------

def _cache_path():
    return config.CACHE_DIR / CACHE_NAME


def _read_cache() -> dict | None:
    try:
        with _cache_path().open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
        return payload if isinstance(payload, dict) and "fx" in payload else None
    except (OSError, ValueError):
        return None


def _write_cache(payload: dict) -> None:
    try:
        config.ensure_dirs()
        tmp = _cache_path().with_suffix(".tmp")
        with tmp.open("w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False)
        tmp.replace(_cache_path())
    except OSError as exc:
        log.warning("宏观数据缓存写入失败：%s", exc)


# --- 对外入口 ---------------------------------------------------------------

def _asean_macro_fields(stats: dict | None) -> dict:
    stats = stats if isinstance(stats, dict) else {}
    return {
        "policy_rates": stats.get("policy_rates") if isinstance(stats.get("policy_rates"), list) else [],
        "fx_history": stats.get("fx_history") if isinstance(stats.get("fx_history"), dict) else {},
        "gdp_growth": stats.get("gdp_growth") if isinstance(stats.get("gdp_growth"), list) else [],
    }


def fetch_macro(now: datetime | None = None) -> dict:
    """抓取并计算 operating_factors.macro。

    返回结构保持 {asof, fx_base, fx, commodities} 向后兼容，并附加东盟官方
    统计扩展字段；离线时相关字段为空或用上一份缓存兜底，绝不抛异常。
    """
    moment = now or config.utc_now()
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    asof = moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    taxonomy = industry.load_taxonomy()
    today: dict[str, float] = {}
    week_ago: dict[str, float] = {}
    commodities: list[dict] = []
    official_stats: dict = {}
    try:
        with ThreadPoolExecutor(max_workers=3) as pool:
            fx_future = pool.submit(_fetch_rates, moment)
            oil_future = pool.submit(_build_commodities, moment)
            stats_future = pool.submit(asean_stats.fetch_asean_official_stats, moment)
            today, week_ago = fx_future.result()
            commodities = oil_future.result()
            official_stats = stats_future.result()
    except Exception as exc:  # noqa: BLE001 - 兜底，绝不让宏观层拖垮整轮
        log.warning("宏观数据抓取异常：%s", exc)

    fx = _build_fx(today, week_ago, taxonomy) if today else []
    payload = {
        "asof": asof,
        "fx_base": "CNY",
        "fx": fx,
        "commodities": commodities,
        **_asean_macro_fields(official_stats),
    }

    if fx or any(item.get("price") for item in commodities):
        _write_cache(payload)
        return payload

    cached = _read_cache()
    if cached:
        log.warning("宏观数据全部失败，使用缓存兜底")
        cached.update(_asean_macro_fields(cached))
        return cached
    return payload
