"""月报观察名单、城市供应与交易台账的确定性一致性检查（只报问题，不改数据）。

- 状态过期：标着计划/确认/待核实，但开业日期早于截止日，或进度说明写着已开业。
- 品牌一致性：品牌与酒店中文名明显对不上（如品牌 Marriott、名称“万怡”），
  或品牌归属与集团不符（如 NoMad 归到雅高）。
- 未来供应：城市在建榜必须只统计未开业项目，并与观察名单逐城对得上。
- 交易算术：本币金额 × 汇率 与美元金额、单房价格必须一致；文案里写的汇率
  必须与实际用于换算的汇率一致。
- 来源必填（2026-12 起）：观察名单与交易每条都要有可打开的 source_url 和 last_verified，
  前端据此给每条记录挂出处；没有来源的记录不能进月报。
"""

from __future__ import annotations

import re
from typing import Any

# 品牌 → (酒店名中应出现的中文/英文标记, 母集团 id)。顺序即匹配优先级：具体品牌在前。
BRAND_MARKERS: tuple[tuple[str, tuple[str, ...], str], ...] = (
    ("jw marriott", ("JW",), "marriott"),
    ("courtyard", ("万怡", "Courtyard"), "marriott"),
    ("fairfield", ("万枫", "Fairfield"), "marriott"),
    ("four points", ("福朋", "Four Points"), "marriott"),
    ("tribute portfolio", ("臻品之选", "Tribute"), "marriott"),
    ("ritz-carlton", ("丽思卡尔顿", "Ritz"), "marriott"),
    ("st. regis", ("瑞吉", "St. Regis"), "marriott"),
    ("westin", ("威斯汀", "Westin"), "marriott"),
    ("sheraton", ("喜来登", "Sheraton"), "marriott"),
    ("moxy", ("Moxy",), "marriott"),
    ("marriott", ("万豪", "Marriott"), "marriott"),
    ("waldorf astoria", ("华尔道夫", "Waldorf"), "hilton"),
    ("conrad", ("康莱德", "Conrad"), "hilton"),
    ("nomad", ("NoMad",), "hilton"),
    ("signia", ("Signia",), "hilton"),
    ("canopy", ("Canopy",), "hilton"),
    ("mövenpick", ("瑞享", "Mövenpick", "Movenpick"), "accor"),
    ("movenpick", ("瑞享", "Mövenpick", "Movenpick"), "accor"),
    ("sofitel", ("索菲特", "Sofitel"), "accor"),
    ("pullman", ("铂尔曼", "Pullman"), "accor"),
    ("novotel", ("诺富特", "Novotel"), "accor"),
    ("mercure", ("美居", "Mercure"), "accor"),
    ("voco", ("voco",), "ihg"),
    ("crowne plaza", ("皇冠假日", "Crowne Plaza"), "ihg"),
    ("intercontinental", ("洲际", "InterContinental"), "ihg"),
    ("park hyatt", ("柏悦", "Park Hyatt"), "hyatt"),
    ("grand hyatt", ("君悦", "Grand Hyatt"), "hyatt"),
    ("avani", ("安凡尼", "Avani"), "minor"),
    ("anantara", ("安纳塔拉", "Anantara"), "minor"),
)
FUTURE_STATUSES = {"confirmed", "planned", "tbd", "watching", "delayed"}
OPENED_NOTE_RE = re.compile(r"已(?:于[^，。；]{0,16})?开业|已正式开业|正式迎客|opened\b", re.I)
RATE_TEXT_RE = re.compile(
    r"1\s*美元\s*[≈=约]\s*([\d,.]+)\s*(新元|新加坡元|泰铢|令吉|林吉特|印尼盾|越南盾|比索|人民币)"
    r"|1\s*(新元|新加坡元|泰铢|令吉|林吉特|印尼盾|越南盾|比索|人民币)\s*[≈=约]\s*([\d,.]+)\s*美元"
)
CURRENCY_BY_NAME = {"新元": "SGD", "新加坡元": "SGD", "泰铢": "THB", "令吉": "MYR", "林吉特": "MYR",
                    "印尼盾": "IDR", "越南盾": "VND", "比索": "PHP", "人民币": "CNY"}


def _issue(rule: str, severity: str, path: str, message: str, scope: str = "monthly") -> dict:
    return {"rule": rule, "scope": scope, "severity": severity, "path": path, "message": message}


def _rows(value: Any) -> list[dict]:
    return [row for row in value if isinstance(row, dict)] if isinstance(value, list) else []


def _num(value: Any) -> float | None:
    return None if isinstance(value, bool) or not isinstance(value, (int, float)) else float(value)


def brand_marker(brand: Any) -> tuple[str, tuple[str, ...], str] | None:
    text = str(brand or "").strip().lower()
    return next((entry for entry in BRAND_MARKERS if entry[0] in text), None) if text else None


def check_watchlist(items: list[dict], cutoff: str, path: str = "supply_pipeline.watchlist_items") -> list[dict]:
    out: list[dict] = []
    cutoff = str(cutoff or "")[:10]
    for idx, row in enumerate(_rows(items)):
        here = f"{path}[{idx}]"
        status = str(row.get("status") or "").lower()
        name = str(row.get("hotel_name") or "")
        opened_at = str(row.get("expected_open") or "")
        if status in FUTURE_STATUSES:
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}", opened_at) and cutoff and opened_at < cutoff:
                out.append(_issue("watchlist_stale_status", "error", f"{here}.status",
                                  f"{name} 开业日期 {opened_at} 早于截止日 {cutoff}，状态仍为 {status}"))
            elif re.fullmatch(r"\d{4}-\d{2}", opened_at) and cutoff and opened_at < cutoff[:7]:
                out.append(_issue("watchlist_stale_status", "warning", f"{here}.status",
                                  f"{name} 预计开业月份 {opened_at} 已过，状态仍为 {status}"))
            if OPENED_NOTE_RE.search(str(row.get("progress_note") or "")):
                out.append(_issue("watchlist_stale_status", "error", f"{here}.status",
                                  f"{name} 进度说明写明已开业，状态仍为 {status}"))
        marker = brand_marker(row.get("brand"))
        if marker:
            key, tokens, group = marker
            if name and not any(t.lower() in name.lower() for t in tokens):
                out.append(_issue("watchlist_brand_name_mismatch", "error", f"{here}.brand",
                                  f"品牌 {row.get('brand')!r} 与酒店名 {name!r} 不一致（名称应含 {'/'.join(tokens)}）"))
            gid = str(row.get("group_id") or "").lower()
            if gid and gid != group:
                out.append(_issue("watchlist_brand_group_mismatch", "error", f"{here}.group_id",
                                  f"品牌 {row.get('brand')!r} 属于 {group}，不应归到 {gid}"))
    return out


def check_city_supply(items: list[dict], summary: list[dict], path: str = "supply_pipeline.city_supply_summary") -> list[dict]:
    """城市在建榜必须等于观察名单中未开业项目的逐城合计。"""
    expected: dict[tuple[str, str], list[int]] = {}
    for row in _rows(items):
        if str(row.get("status") or "").lower() == "opened" or not row.get("city"):
            continue
        key = (str(row.get("country_iso") or "").upper(), str(row.get("city")).strip())
        bucket = expected.setdefault(key, [0, 0])
        bucket[0] += 1
        bucket[1] += int(_num(row.get("rooms")) or 0)
    out: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for idx, row in enumerate(_rows(summary)):
        key = (str(row.get("country_iso") or "").upper(), str(row.get("city") or "").strip())
        seen.add(key)
        want = expected.get(key, [0, 0])
        got = [int(_num(row.get("projects")) or 0), int(_num(row.get("rooms")) or 0)]
        if got != want:
            out.append(_issue("city_supply_double_count", "error", f"{path}[{idx}]",
                              f"{key[1]} 在建榜为 {got[0]} 个项目/{got[1]} 间，按未开业观察名单应为 {want[0]}/{want[1]}"
                              "（已开业项目不得计入未来供应）"))
    for key, want in expected.items():
        if key not in seen and want[0]:
            out.append(_issue("city_supply_double_count", "error", path, f"{key[1]} 有未开业项目但未出现在在建榜"))
    return out


def _within(actual: float, expected: float, rel: float = 0.005, absolute: float = 0.1) -> bool:
    return abs(actual - expected) <= max(absolute, abs(expected) * rel)


def _text_rates(row: dict) -> list[tuple[str, float]]:
    """从文案中提取写明的汇率，统一成 (币种, 1 美元 = x 本币)。"""
    found: list[tuple[str, float]] = []
    text = " ".join(str(row.get(k) or "") for k in ("conversion_note", "fx_note", "summary"))
    for m in RATE_TEXT_RE.finditer(text):
        if m.group(1):
            found.append((CURRENCY_BY_NAME[m.group(2)], float(m.group(1).replace(",", ""))))
        else:
            value = float(m.group(4).replace(",", ""))
            if value > 0:
                found.append((CURRENCY_BY_NAME[m.group(3)], 1.0 / value))
    return found


def check_transactions(items: list[dict], path: str = "investment_property.transactions") -> list[dict]:
    out: list[dict] = []
    for idx, row in enumerate(_rows(items)):
        here, label = f"{path}[{idx}]", row.get("property_name") or row.get("id") or idx
        currency = str(row.get("currency") or "").upper()
        local, usd_m = _num(row.get("deal_value_local")), _num(row.get("deal_value_usd_m"))
        rooms, ppk, ppk_usd = _num(row.get("rooms")), _num(row.get("price_per_key_local")), _num(row.get("price_per_key_usd_k"))
        rate = _num(row.get("fx_usd_rate"))
        for code, text_rate in _text_rates(row):
            if code == currency and rate and not _within(text_rate, rate, rel=0.005, absolute=0):
                out.append(_issue("transaction_fx_consistency", "error", f"{here}.fx_usd_rate",
                                  f"{label} 文案写明 1 美元≈{text_rate:.4g}，实际换算用 {rate:.4g}"))
            rate = rate or (text_rate if code == currency else None)
        if rooms and local and ppk is not None and not _within(ppk, local / rooms, rel=0, absolute=1.0):
            out.append(_issue("transaction_price_per_key", "error", f"{here}.price_per_key_local",
                              f"{label} 单房价 {ppk:,.0f} ≠ 金额/房量 {local / rooms:,.0f}"))
        if not rate or currency == "USD":
            continue
        if local and usd_m is not None and not _within(usd_m, local / rate / 1e6):
            out.append(_issue("transaction_usd_arithmetic", "error", f"{here}.deal_value_usd_m",
                              f"{label} 美元金额 {usd_m}m 与 {local:,.0f} {currency} ÷ {rate:.4g} = {local / rate / 1e6:.1f}m 不符"))
        if ppk and ppk_usd is not None and not _within(ppk_usd, ppk / rate / 1000):
            out.append(_issue("transaction_usd_arithmetic", "error", f"{here}.price_per_key_usd_k",
                              f"{label} 美元单房价 {ppk_usd}k 与 {ppk:,.0f} ÷ {rate:.4g} = {ppk / rate / 1000:.1f}k 不符"))
    return out


SOURCE_REQUIRED_FROM = "2026-12"


def check_sources(items: list[dict], path: str, month: str = "") -> list[dict]:
    """记录所属月份（月报月份、highlight_month、last_verified 取最晚）≥ 2026-12 时，来源必填。"""
    out: list[dict] = []
    for idx, row in enumerate(_rows(items)):
        row_month = max(str(month or "")[:7], str(row.get("highlight_month") or "")[:7],
                        str(row.get("last_verified") or "")[:7])
        if row_month < SOURCE_REQUIRED_FROM:
            continue
        label = row.get("hotel_name") or row.get("property_name") or row.get("id") or idx
        if not re.match(r"https?://", str(row.get("source_url") or "")):
            out.append(_issue("monthly_source_required", "error", f"{path}[{idx}].source_url",
                              f"{label} 缺少可打开的来源链接（{row_month} 起必填）"))
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(row.get("last_verified") or "")):
            out.append(_issue("monthly_source_required", "error", f"{path}[{idx}].last_verified",
                              f"{label} 缺少核实日期 last_verified（YYYY-MM-DD）"))
    return out


def run_monthly_checks(report: dict) -> list[dict]:
    supply = report.get("supply_pipeline") if isinstance(report.get("supply_pipeline"), dict) else {}
    investment = report.get("investment_property") if isinstance(report.get("investment_property"), dict) else {}
    items = _rows(supply.get("watchlist_items"))
    issues = check_watchlist(items, str(report.get("cutoff_date") or ""))
    if isinstance(supply.get("city_supply_summary"), list):
        issues += check_city_supply(items, supply["city_supply_summary"])
    month = str(report.get("month") or "")
    issues += check_sources(items, "supply_pipeline.watchlist_items", month)
    issues += check_sources(_rows(investment.get("transactions")), "investment_property.transactions", month)
    return issues + check_transactions(_rows(investment.get("transactions")))
