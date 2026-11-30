"""月度投研报告的纯函数与确定性计算；不读写文件、不访问网络、不调用 LLM。"""
from __future__ import annotations

import copy
import hashlib
import re
from typing import Any

WATCH_STATUS_LABELS = {
    "opened": "已开业", "confirmed": "已确认", "planned": "计划中",
    "delayed": "推迟", "tbd": "日期待核实", "watching": "观察中",
}
WATCH_STATUS_RANK = {"watching": 0, "tbd": 10, "planned": 20, "delayed": 30, "confirmed": 40, "opened": 50}
TIER_LABELS = {
    "luxury": "奢华", "upper_upscale": "高端", "upscale": "中高端", "midscale": "中端",
    "economy": "经济型", "lifestyle": "生活方式", "serviced_apt": "服务式公寓",
}
TIER_ORDER = {key: idx for idx, key in enumerate(TIER_LABELS)}
SEA_ISOS = {"BRN", "KHM", "IDN", "LAO", "MYS", "MMR", "PHL", "SGP", "THA", "TLS", "VNM"}
CURRENCY_NAMES = {
    "SGD": "新元", "MYR": "令吉", "THB": "泰铢", "IDR": "印尼盾", "VND": "越南盾",
    "PHP": "比索", "USD": "美元", "CNY": "人民币",
}
_BROAD_CITY_MARKERS = ("多城", "全国", "未知", "核心一二线", "及", "、", "/", "各地")


def _rows(value: Any) -> list[dict]:
    return [row for row in value if isinstance(row, dict)] if isinstance(value, list) else []


def _num(value: Any) -> float | None:
    return None if isinstance(value, bool) or not isinstance(value, (int, float)) else float(value)


def _emptyish(value: Any) -> bool:
    return value is None or value == "" or value == [] or value == {}


def _norm_text(value: Any) -> str:
    return re.sub(r"\s+", "", str(value or "").strip().lower())


def _business_key(row: dict) -> tuple[str, str] | None:
    hotel = _norm_text(row.get("hotel_name") or row.get("property_name"))
    city = _norm_text(row.get("city"))
    return (hotel, city) if hotel and city else None


def _row_ids(row: dict) -> set[str]:
    ids = {str(row.get("id")).strip().lower()} if row.get("id") else set()
    ids.update(str(x).strip().lower() for x in row.get("_source_ids") or [] if str(x).strip())
    return {x for x in ids if x}


def _same_watch_item(left: dict, right: dict) -> bool:
    if _row_ids(left) & _row_ids(right):
        return True
    left_key, right_key = _business_key(left), _business_key(right)
    if left_key and right_key and left_key == right_key:
        return True
    # 名称写法不同（中文名 vs 英文原名）但同国同城、房量一致，视为同一项目
    rooms = _num(left.get("rooms"))
    return bool(rooms and rooms > 0 and rooms == _num(right.get("rooms"))
                and _norm_text(left.get("city")) == _norm_text(right.get("city"))
                and str(left.get("country_iso") or "").upper() == str(right.get("country_iso") or "").upper())


def _valid_status(value: Any) -> str:
    status = str(value or "").strip().lower()
    return status if status in WATCH_STATUS_LABELS else "watching"


def _stronger_status(*values: Any) -> str:
    statuses = [_valid_status(value) for value in values if value is not None]
    return max(statuses, key=lambda s: (WATCH_STATUS_RANK[s], s == "opened")) if statuses else "watching"


def _merge_preferred(preferred: dict, fallback: dict, status_override: bool = False) -> dict:
    """preferred 字段优先，fallback 只补缺；状态按生命周期取更靠后的阶段。

    status_override=True 表示 preferred 是更晚核实的人工更正：它写出的字段（包括显式置空）
    与状态都直接以它为准（允许把误标的“已确认”改回“计划中”、清掉错误来源链接）。
    """
    merged = copy.deepcopy(fallback)
    for key, value in preferred.items():
        if key != "_source_ids" and (status_override or not _emptyish(value) or key not in merged):
            merged[key] = copy.deepcopy(value)
    if status_override and preferred.get("status") is not None:
        merged["status"] = _valid_status(preferred.get("status"))
    elif preferred.get("status") is not None or fallback.get("status") is not None:
        merged["status"] = _stronger_status(preferred.get("status"), fallback.get("status"))
    ids = _row_ids(preferred) | _row_ids(fallback)
    if ids:
        merged["_source_ids"] = sorted(ids)
    verified = [str(x) for x in (preferred.get("last_verified"), fallback.get("last_verified")) if x]
    if verified:
        merged["last_verified"] = max(verified)
    return merged


def _stable_hash(text: str, size: int = 10) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:size]


def _specific_city(value: Any) -> bool:
    city = str(value or "").strip()
    return bool(city) and not any(marker in city for marker in _BROAD_CITY_MARKERS)


def _candidate_from_signing(row: dict) -> dict | None:
    """把具体城市签约/开业记录转成观察名单候选；模糊多城市记录不转。"""
    iso = str(row.get("country_iso") or "").strip().upper()
    city = str(row.get("city") or "").strip()
    if iso not in SEA_ISOS or not _specific_city(city):
        return None
    if str(row.get("group_id") or "").lower() == "jinjiang":
        return None  # 锦江项目在 jinjiang_focus.sea_projects 单列，避免开业时刻表重复
    brand = str(row.get("brand") or "").strip()
    group_name = str(row.get("group_name") or "").strip()
    if not (brand or group_name):
        return None
    hotel_name = str(row.get("hotel_name") or row.get("property_name") or "").strip()
    properties_count = _num(row.get("properties_count"))
    if not hotel_name and properties_count and properties_count > 1:
        return None
    if not hotel_name:
        hotel_name = f"{city}{brand or group_name}项目"
    action = str(row.get("action") or "").strip().lower()
    date = str(row.get("date") or "").strip()
    status = "opened" if action == "opening" else ("planned" if row.get("expected_open") else "watching")
    candidate = {
        "id": f"wl-{_stable_hash(iso + '|' + city + '|' + hotel_name)}",
        "hotel_name": hotel_name,
        "group_id": row.get("group_id"), "group_name": group_name or None, "group_camp": row.get("group_camp"),
        "brand": brand or None, "tier": row.get("tier"), "country_iso": iso, "country_zh": row.get("country_zh"),
        "city": city, "rooms": row.get("rooms"), "rooms_unit": "间客房", "owner": row.get("partner"),
        "expected_open": row.get("expected_open"), "status": status,
        "is_conversion": action == "conversion" or row.get("deal_model") == "conversion",
        "highlight_month": date[:7] if len(date) >= 7 else None,
        "progress_note": f"{date} 披露{row.get('action_label') or '签约/开业'}，继续跟踪项目进度" if date else "由签约台账补充，继续跟踪项目进度",
        "source_name": row.get("source_name"), "source_url": row.get("source_url"), "last_verified": date or None,
    }
    return {key: value for key, value in candidate.items() if value is not None}


def _open_label(value: Any) -> str:
    text = str(value or "").strip()
    match = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", text)
    return f"{int(match.group(1))}年{int(match.group(2))}月{int(match.group(3))}日" if match else text


def _finalize_watch_item(row: dict) -> dict:
    item = copy.deepcopy(row)
    item.pop("_source_ids", None)
    status = _valid_status(item.get("status"))
    item["status"] = status
    item["status_label"] = WATCH_STATUS_LABELS[status]
    rooms = _num(item.get("rooms"))
    item["rooms"] = int(round(rooms)) if rooms is not None and rooms >= 0 else None
    item.setdefault("rooms_unit", "间客房")
    if item.get("expected_open") and not item.get("expected_open_label"):
        item["expected_open_label"] = _open_label(item.get("expected_open"))
    if not item.get("id"):
        item["id"] = f"wl-{_stable_hash(str(item.get('country_iso')) + '|' + str(item.get('city')) + '|' + str(item.get('hotel_name')))}"
    if not item.get("progress_note"):
        notes = {
            "opened": "已披露开业", "confirmed": "开业时间已确认，继续跟踪筹备进度",
            "planned": "项目仍在计划/筹建阶段", "delayed": "项目进度推迟，等待新的开业口径",
            "tbd": "开业日期尚待核实", "watching": "纳入观察名单，等待后续披露",
        }
        item["progress_note"] = notes[status]
    return item


def _watch_rank(row: dict, priority: int) -> tuple:
    """人工口径（种子 20 / 既有台账 30）按 last_verified 新者优先，同日再按来源优先级；签约候选（10）永远垫底。"""
    curated = priority >= 20
    return (curated, str(row.get("last_verified") or "") if curated else "", priority)


def normalize_watchlist(items: list[dict], existing_items: list[dict] | None = None, signings: list[dict] | None = None) -> list[dict]:
    """按 id 或 (hotel_name, city) 合并观察名单；更晚核实的人工口径优先，同日既有台账优先。"""
    entries: list[tuple[dict, int]] = []

    def add(raw: dict, priority: int) -> None:
        if not isinstance(raw, dict):
            return
        row = copy.deepcopy(raw)
        if not row.get("id") and not _business_key(row):
            return
        for idx, (old, old_priority) in enumerate(entries):
            if not _same_watch_item(row, old):
                continue
            new_rank, old_rank = _watch_rank(row, priority), _watch_rank(old, old_priority)
            newer_fix = new_rank[0] and old_rank[0] and new_rank[1] != old_rank[1]
            if new_rank >= old_rank:
                merged = _merge_preferred(row, old, status_override=newer_fix)
            else:
                merged = _merge_preferred(old, row, status_override=newer_fix)
            entries[idx] = (merged, max(priority, old_priority))
            return
        entries.append((row, priority))

    for row in _rows(items):
        add(row, 20)
    for row in _rows(existing_items or []):
        add(row, 30)
    for signing in _rows(signings or []):
        candidate = _candidate_from_signing(signing)
        if candidate:
            add(candidate, 10)
    return [_finalize_watch_item(row) for row, _priority in entries]


def counts_as_future_supply(row: dict) -> bool:
    """已开业项目不再计入未来/在建供应。"""
    return _valid_status(row.get("status")) != "opened" if row.get("status") is not None else True


def compute_city_supply_summary(watchlist_items: list[dict]) -> list[dict]:
    """按城市聚合未开业项目的项目数、客房数与主导档次，按客房数降序；已开业项目不计入。"""
    buckets: dict[tuple[str, str], dict] = {}
    for row in _rows(watchlist_items):
        city = str(row.get("city") or "").strip()
        if not city or not counts_as_future_supply(row):
            continue
        iso = str(row.get("country_iso") or "").strip().upper()
        bucket = buckets.setdefault((iso, city), {
            "city": city, "country_iso": iso, "country_zh": row.get("country_zh"),
            "projects": 0, "rooms": 0, "_tiers": {},
        })
        bucket["projects"] += 1
        rooms = _num(row.get("rooms")) or 0.0
        bucket["rooms"] += int(round(rooms)) if rooms > 0 else 0
        tier = str(row.get("tier") or "").strip()
        if tier:
            bucket["_tiers"][tier] = bucket["_tiers"].get(tier, 0.0) + (rooms if rooms > 0 else 1.0)
    output: list[dict] = []
    for bucket in buckets.values():
        tiers = bucket.pop("_tiers")
        dominant = ""
        if tiers:
            ordered = sorted(tiers.items(), key=lambda pair: (-pair[1], TIER_ORDER.get(pair[0], 99), pair[0]))
            top = ordered[0][1]
            dominant = "/".join(TIER_LABELS.get(t, t) for t, w in ordered if w == top)[:80]
        bucket["dominant_tier"] = dominant
        output.append(bucket)
    output.sort(key=lambda row: (-int(row["rooms"]), -int(row["projects"]), row["country_iso"], row["city"]))
    return output


def _fx_rate(fx_rates: dict[str, float] | None, currency: str) -> float | None:
    value = fx_rates.get(currency.upper()) if isinstance(fx_rates, dict) else None
    if isinstance(value, dict):
        value = value.get("usd_rate")
    rate = _num(value)
    if not rate or rate <= 0:
        return None
    return rate if rate >= 1 else 1.0 / rate


def _price_display(value: int, currency: str) -> str:
    name = CURRENCY_NAMES.get(currency.upper(), currency.upper())
    if value >= 10000:
        amount = f"{value / 10000:.2f}".rstrip("0").rstrip(".")
        return f"约 {amount} 万{name}/间"
    return f"约 {value:,} {name}/间"


def _rate_text(rate: float) -> str:
    return f"{rate:,.0f}" if rate >= 1000 else f"{rate:.4f}".rstrip("0").rstrip(".")


def enrich_transactions(items: list[dict], fx_rates: dict[str, float] | None = None) -> list[dict]:
    """重算单房价格与美元口径，金额、单房价、换算说明三者用同一个汇率。

    行内已固定 ``fx_usd_rate``（1 美元 = rate 本地货币，交易披露时点）就用它；否则用
    fx_rates 快照（主口径同上，小于 1 时按倒数兼容），并把实际用到的汇率写回行内。
    """
    output: list[dict] = []
    for raw in _rows(items):
        row = copy.deepcopy(raw)
        rooms = _num(row.get("rooms"))
        deal_value = _num(row.get("deal_value_local"))
        currency = str(row.get("currency") or "").strip().upper()
        pinned = _num(row.get("fx_usd_rate"))
        rate = (pinned if pinned and pinned > 0 else None) or (_fx_rate(fx_rates, currency) if currency else None)
        if rate and currency and currency != "USD" and deal_value and deal_value > 0:
            if not pinned:
                row["fx_usd_rate"] = round(rate, 4) if rate < 1000 else round(rate, 1)
                row.setdefault("fx_rate_basis", "生成时汇率快照")
            row["deal_value_usd_m"] = round(deal_value / rate / 1_000_000, 1)
            row["fx_note"] = (f"美元换算按 1 美元≈{_rate_text(rate)} {CURRENCY_NAMES.get(currency, currency)}"
                              f"（{row.get('fx_rate_basis') or '交易披露时点汇率'}）")
        if rooms and rooms > 0 and deal_value and deal_value > 0:
            price_local = int(round(deal_value / rooms))
            row["price_per_key_local"] = price_local
            if currency and not row.get("price_per_key_display"):
                row["price_per_key_display"] = _price_display(price_local, currency)
            if rate and currency != "USD":
                row["price_per_key_usd_k"] = round(price_local / rate / 1000, 1)
        output.append(row)
    return output


def _month_key(value: Any) -> str | None:
    match = re.search(r"(20\d{2})[-/](\d{1,2})", str(value or "").strip())
    return f"{match.group(1)}-{int(match.group(2)):02d}" if match else None


def _millions(value: Any) -> float | None:
    number = _num(value)
    if number is None:
        return None
    return round(number / 1_000_000, 3) if abs(number) >= 1000 else round(number, 3)


def _official_malaysia_trend(official_stats: dict | None) -> list[dict]:
    if not isinstance(official_stats, dict):
        return []
    source_rows = []
    for key in ("malaysia_arrivals", "malaysia_monthly_arrivals", "dosm_malaysia_arrivals"):
        if isinstance(official_stats.get(key), list):
            source_rows = official_stats[key]
            break
    trend: list[dict] = []
    for raw in _rows(source_rows):
        month = _month_key(raw.get("month") or raw.get("date") or raw.get("period"))
        arrivals = None
        for key in ("arrivals_m", "visitor_arrivals_m", "tourist_arrivals_m", "value_m"):
            arrivals = _num(raw.get(key))
            if arrivals is not None:
                arrivals = round(arrivals, 3)
                break
        if arrivals is None:
            for key in ("arrivals", "visitors", "visitor_arrivals", "value"):
                arrivals = _millions(raw.get(key))
                if arrivals is not None:
                    break
        if not month or arrivals is None:
            continue
        row = {"month": month, "arrivals_m": arrivals}
        for key in ("occupancy_pct", "revpar", "adr"):
            value = _num(raw.get(key))
            if value is not None:
                row[key] = round(value, 2)
        trend.append(row)
    trend.sort(key=lambda row: row["month"])
    return trend


def enrich_demand_markets(markets: list[dict], official_stats: dict | None = None) -> list[dict]:
    """重算目标进度、中国客群占比，并补入马来西亚官方月度序列。"""
    output: list[dict] = []
    malaysia_trend = _official_malaysia_trend(official_stats)
    for raw in _rows(markets):
        row = copy.deepcopy(raw)
        ytd = _num(row.get("arrivals_ytd_m"))
        target = _num(row.get("arrivals_target_m"))
        china = _num(row.get("china_arrivals_m"))
        row["target_progress_pct"] = round(ytd / target * 100, 1) if ytd is not None and target else None
        row["china_share_pct"] = round(china / ytd * 100, 1) if china is not None and ytd else None
        if str(row.get("iso") or "").upper() == "MYS" and malaysia_trend:
            by_month = {str(x.get("month")): dict(x) for x in _rows(row.get("monthly_trend")) if x.get("month")}
            for official in malaysia_trend:
                merged = by_month.get(official["month"], {})
                merged.update({key: value for key, value in official.items() if value is not None})
                by_month[official["month"]] = merged
            row["monthly_trend"] = [by_month[key] for key in sorted(by_month)]
        output.append(row)
    return output


def _merge_entity_rows(primary: list[dict], fallback: list[dict], key_field: str = "iso") -> list[dict]:
    """primary 行优先，fallback 补同 ISO 的缺失字段并追加缺失市场。"""
    entries: list[tuple[dict, int]] = []

    def key(row: dict) -> str:
        return str(row.get(key_field) or row.get("country_iso") or row.get("country_zh") or "").upper()

    def add(row: dict, priority: int) -> None:
        row_key = key(row)
        for idx, (old, old_priority) in enumerate(entries):
            if row_key and key(old) == row_key:
                merged = _merge_preferred(row, old) if priority >= old_priority else _merge_preferred(old, row)
                merged.pop("_source_ids", None)
                entries[idx] = (merged, max(priority, old_priority))
                return
        entries.append((copy.deepcopy(row), priority))

    for item in _rows(fallback):
        add(item, 10)
    for item in _rows(primary):
        add(item, 20)
    rows = [row for row, _priority in entries]
    for row in rows:
        row.pop("_source_ids", None)
    return rows


def _merge_fx_history(existing: Any, macro: dict | None, official: dict | None) -> dict:
    merged = copy.deepcopy(existing) if isinstance(existing, dict) else {}
    for source in ((macro or {}).get("fx_history"), (official or {}).get("fx_history")):
        if not isinstance(source, dict):
            continue
        for key, value in source.items():
            if key == "series" and isinstance(value, dict):
                series = merged.setdefault("series", {})
                if isinstance(series, dict):
                    for code, rows in value.items():
                        if rows:
                            series[code] = copy.deepcopy(rows)
            elif not _emptyish(value):
                merged[key] = copy.deepcopy(value)
    return merged


def merge_macro_cost(macro_cost: dict, macro: dict | None, official_stats: dict | None) -> dict:
    """融合种子、实时宏观层与官方统计层；种子优先，官方数据补缺。"""
    merged = copy.deepcopy(macro_cost) if isinstance(macro_cost, dict) else {}
    macro = macro if isinstance(macro, dict) else {}
    official = official_stats if isinstance(official_stats, dict) else {}
    live_fx = macro.get("fx_snapshot") or macro.get("fx")
    if isinstance(live_fx, list) and live_fx:
        merged["fx_snapshot"] = copy.deepcopy(live_fx)
    elif not isinstance(merged.get("fx_snapshot"), list) and isinstance(merged.get("fx"), list):
        merged["fx_snapshot"] = copy.deepcopy(merged["fx"])
    live_commodities = macro.get("commodities")
    if isinstance(live_commodities, list) and live_commodities:
        merged["commodities"] = copy.deepcopy(live_commodities)
    merged["fx_history"] = _merge_fx_history(merged.get("fx_history"), macro, official)
    policy_fallback = _rows(macro.get("policy_rates")) + _rows(official.get("policy_rates"))
    merged["policy_rates"] = _merge_entity_rows(_rows(merged.get("policy_rates")), policy_fallback)
    gdp_fallback = _rows(macro.get("gdp_growth")) + _rows(official.get("gdp_growth"))
    merged["gdp_growth"] = _merge_entity_rows(_rows(merged.get("gdp_growth")), gdp_fallback)
    return merged
