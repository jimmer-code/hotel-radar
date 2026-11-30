"""锦江东南亚月度投研报告构建与发布。"""
from __future__ import annotations
import calendar
import copy
import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any
from . import config
from .edition import write_json_atomic
from .monthly_models import compute_city_supply_summary, enrich_demand_markets, enrich_transactions, merge_macro_cost, normalize_watchlist
from .validation.monthly_rules import validate_monthly_report
DEFAULT_MARKETS = ["MYS", "IDN", "VNM", "THA", "SGP", "PHL"]
STRESS_DEFAULTS = {
    "base_occupancy_pct": 68.0, "base_adr_usd": 78.0, "base_gop_margin_pct": 34.0,
    "labor_share_of_rev_pct": 24.0, "energy_share_of_rev_pct": 8.5, "import_fnb_share_of_rev_pct": 11.0,
    "debt_rate_pct": 6.0, "default_labor_hike_pct": 10.0, "default_energy_hike_pct": 12.0,
    "default_fx_depreciation_pct": 6.0, "default_rate_hike_bps": 50,
}
SECTIONS = (
    "executive_summary", "demand_performance", "macro_cost", "competitive_landscape", "supply_pipeline",
    "investment_property", "risk_radar", "events_calendar", "jinjiang_focus",
)
def _log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)
def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
def _rows(value: Any) -> list[dict]:
    return [row for row in value if isinstance(row, dict)] if isinstance(value, list) else []
def _num(value: Any) -> float | None:
    return None if isinstance(value, bool) or not isinstance(value, (int, float)) else float(value)
def _month_parts(month: str) -> tuple[int, int]:
    if not re.fullmatch(r"\d{4}-\d{2}", month or ""):
        raise ValueError(f"month 必须是 YYYY-MM：{month!r}")
    year, mon = month.split("-")
    return int(year), int(mon)
def _load_seed(month: str) -> dict | None:
    year, mon = _month_parts(month)
    payload = _read_json(config.INDUSTRY_DIR / f"monthly_seed_{year}_{mon:02d}.json")
    return copy.deepcopy(payload) if isinstance(payload, dict) else None
def _load_editions(out_dir: Path, month: str) -> list[dict]:
    rows = []
    for path in sorted((out_dir / "editions").glob(f"{month}-*.json")) if (out_dir / "editions").is_dir() else []:
        payload = _read_json(path)
        if isinstance(payload, dict):
            rows.append(payload)
    return sorted(rows, key=lambda row: str(row.get("edition") or ""))
def _collect_signings(out_dir: Path, editions: list[dict]) -> list[dict]:
    rows = []
    ledger = _read_json(out_dir / "signings.json")
    if isinstance(ledger, dict):
        rows.extend(_rows(ledger.get("items")))
    for edition in editions:
        rows.extend(_rows(edition.get("signings_today")))
    from .signings import clean_ledger, load_overrides
    merged, _rejected = clean_ledger(rows, overrides=load_overrides())  # 与日报台账同一套收录范围、事件去重与人工更正
    return merged
def _month_signings(signings: list[dict], month: str) -> list[dict]:
    return [row for row in signings if str(row.get("date") or "").startswith(month)]
def _cutoff_date(month: str, editions: list[dict]) -> str:
    dates = sorted(str(x.get("edition")) for x in editions if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(x.get("edition") or "")))
    if dates:
        return dates[-1]
    year, mon = _month_parts(month)
    today = date.today()
    return today.isoformat() if today.strftime("%Y-%m") == month else date(year, mon, calendar.monthrange(year, mon)[1]).isoformat()
def _focus_trends(editions: list[dict]) -> list[str]:
    counts: dict[str, int] = {}
    for edition in editions:
        for story in _rows(edition.get("stories")):
            label = str(story.get("category_label") or "").strip()
            if label:
                counts[label] = counts.get(label, 0) + 1
    ranked = sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))
    return [label for label, _ in ranked[:2]] or ["利率、汇率与需求", "新增酒店供应"]
def _highlights_from_signings(signings: list[dict]) -> list[dict]:
    output = []
    for idx, row in enumerate(signings[:3], start=1):
        output.append({
            "id": f"hl-{idx:02d}", "index": f"{idx:02d}", "tag": "签约与开业",
            "title": f"{row.get('group_name') or '酒店集团'}{row.get('city') or ''}{row.get('action_label') or '项目动态'}",
            "fact": str(row.get("summary") or "公开披露的签约/开业记录"),
            "management_implication": "纳入月度供给跟踪，后续以业主或集团披露复核进度。",
            "target_section": "supply_pipeline", "severity": "medium",
            "sources": [{"name": row.get("source_name"), "url": row.get("source_url"), "date": row.get("date")}],
        })
    return output
def _group_moves(signings: list[dict], camp: str) -> list[dict]:
    grouped: dict[str, dict] = {}
    for row in signings:
        if str(row.get("group_camp") or "") != camp:
            continue
        gid = str(row.get("group_id") or row.get("group_name") or "unknown")
        entry = grouped.setdefault(gid, {"group_id": gid, "group_name": row.get("group_name") or gid, "latest_moves": [], "key_partners": [], "markets": [], "entry_model": row.get("deal_model_label") or row.get("deal_model") or ""})
        summary = str(row.get("summary") or "").strip()
        if summary and summary not in entry["latest_moves"] and len(entry["latest_moves"]) < 2:
            entry["latest_moves"].append(summary)
        partner = str(row.get("partner") or "").strip()
        if partner and partner not in entry["key_partners"]:
            entry["key_partners"].append(partner)
        iso = str(row.get("country_iso") or "").strip().upper()
        if iso and iso not in entry["markets"]:
            entry["markets"].append(iso)
    output = []
    for entry in grouped.values():
        entry["latest_moves"] = "；".join(entry["latest_moves"])
        if not entry["key_partners"]:
            entry.pop("key_partners")
        output.append(entry)
    return sorted(output, key=lambda row: str(row.get("group_name") or ""))
def _month_highlights(signings: list[dict]) -> list[dict]:
    keys = ("date", "group_name", "brand", "country_iso", "country_zh", "city", "action", "action_label", "rooms", "summary", "source_name", "source_url")
    return [{key: row.get(key) for key in keys} for row in signings]
def _jinjiang_projects(signings: list[dict]) -> list[dict]:
    rows = []
    for row in signings:
        haystack = f"{row.get('group_id') or ''} {row.get('group_name') or ''} {row.get('brand') or ''}".lower()
        if not any(token in haystack for token in ("jinjiang", "锦江", "卢浮", "louvre", "radisson", "丽笙")):
            continue
        rows.append({
            "hotel_name": row.get("hotel_name") or f"{row.get('city') or ''}{row.get('brand') or '锦江'}项目",
            "brand": row.get("brand"), "country_iso": row.get("country_iso"), "country_zh": row.get("country_zh"),
            "city": row.get("city"), "rooms": row.get("rooms"), "status": "opened" if row.get("action") == "opening" else "pipeline",
            "timeline": row.get("expected_open") or row.get("date"), "summary": row.get("summary"),
        })
    return rows
def _sources_index(editions: list[dict], signings: list[dict]) -> list[dict]:
    seen, output = set(), []
    def add(name: Any, category: str) -> None:
        text = str(name or "").strip()
        if text and text not in seen:
            seen.add(text)
            output.append({"name": text, "category": category})
    for edition in editions:
        for story in _rows(edition.get("stories")):
            for source in _rows(story.get("sources")):
                add(source.get("name"), "每日新闻与集团披露")
    for row in signings:
        add(row.get("source_name"), "签约与开业披露")
    return output

def _base_report(month: str, editions: list[dict], signings: list[dict]) -> dict:
    cutoff = _cutoff_date(month, editions)
    month_rows = _month_signings(signings, month)
    stories_count = sum(len(x.get("stories") or []) for x in editions)
    if editions:
        overview = f"本期覆盖截至{cutoff}的{len(editions)}期日报，共监测{stories_count}条行业动态、{len(month_rows)}条当月签约/开业记录。需求、成本与竞品判断只使用可追溯披露与确定性数据。"
    else:
        overview = "本期未读取到当月日报归档；报告以月度种子底库、既有台账、宏观数据与官方统计为基础。"
    return {
        "schema_version": 1, "month": month, "title": "东南亚市场洞察", "english_title": "SOUTHEAST ASIA MARKET INSIGHTS",
        "client_edition": "锦江酒店 · 东南亚定制版", "cutoff_date": cutoff, "generated_at": config.utc_now_iso(),
        "markets": list(DEFAULT_MARKETS), "focus_trends": _focus_trends(editions),
        "executive_summary": {"overview": overview, "key_highlights": _highlights_from_signings(month_rows)},
        "demand_performance": {
            "overview": "入境需求与酒店经营指标以各国旅游局、统计局及公开行业口径为准；缺失数据不做推断。",
            "methodology_disclaimer": "以下各市场数据来自各国旅游局、中央统计局及公开行业口径，统计周期与样本不同，不构成直接排名。",
            "management_actions": ["按市场分别核对官方口径", "仅与同期数据比较", "将活动档期纳入收益管理"], "markets": [],
        },
        "macro_cost": {
            "overview": "宏观成本章节以实时汇率、商品价格、央行决议与官方 GDP 数据为准；缺失项不做临场估算。",
            "policy_rates": [], "gdp_growth": [], "fx_snapshot": [], "fx_history": {}, "commodities": [],
            "cost_pressures": [], "stress_test_defaults": dict(STRESS_DEFAULTS), "management_implications": [],
        },
        "competitive_landscape": {
            "overview": "竞争格局根据当月可溯源签约、开业与集团披露自动汇总；未披露事项不做推断。", "spotlight_opening": None,
            "global_groups": _group_moves(month_rows, "global"), "sea_local_groups": _group_moves(month_rows, "sea_local"),
            "china_peers": _group_moves(month_rows, "china"), "other_notable_moves": [],
        },
        "supply_pipeline": {
            "overview": "新增供应以项目级观察名单和当月签约/开业台账为准，跨月项目保留人工核实状态。", "window_label": f"{month}月",
            "month_highlights": _month_highlights(month_rows), "long_term_watch_note": "", "watchlist_items": [],
            "city_supply_summary": [], "structural_trends": {"branded_residences_note": "", "conversion_note": ""},
        },
        "investment_property": {
            "overview": "酒店投资与物业交易仅收录公开披露案例，交易金额与单房价格由披露值确定性换算。",
            "disclaimer": "以上为公开披露的部分交易案例，并非交易总量统计。", "transactions": [], "investment_models": [], "jinjiang_implication": "",
        },
        "risk_radar": {"overview": "风险条目仅在日报或官方披露可溯源时纳入；自动底稿不新增无来源风险。", "disruptions": [], "regulatory": [], "management_priorities": []},
        "events_calendar": {"overview": "活动日历仅收录有可追溯来源且会影响住宿需求的公开活动。", "core_takeaway": "收益团队应按目的地核对未来 90 天活动档期。", "items": []},
        "jinjiang_focus": {
            "overview": "锦江相关进展从当月签约、开业与集团披露中提取；未披露进展不做推断。",
            "sea_six_brands": ["Ginco", "Renjoy", "锦江都城", "锦江之星", "麗枫", "7天优品"],
            "sea_projects": _jinjiang_projects(month_rows), "investor_activities": [], "louvre_updates": [], "radisson_updates": [],
            "sea_team_playbook": "", "sources": [],
        },
        "sources_index": _sources_index(editions, month_rows),
    }
def _fill_missing(target: dict, defaults: dict) -> None:
    for key, value in defaults.items():
        if key not in target or target[key] is None or target[key] == "":
            target[key] = copy.deepcopy(value)
        elif isinstance(target[key], dict) and isinstance(value, dict):
            _fill_missing(target[key], value)
def _tx_key(row: dict) -> tuple[Any, ...]:
    # 有 id 只认 id：更正日期/名称时不会因业务键变化而生出重复交易
    return ("id", row["id"]) if row.get("id") else ("biz", row.get("date"), row.get("property_name"), row.get("city"), row.get("country_iso"))
def _merge_transactions(seed_items: list[dict], existing_items: list[dict]) -> list[dict]:
    """既有台账默认覆盖种子；种子 last_verified 更晚（人工更正）时种子优先。"""
    merged: list[dict] = []
    for source_rows in (_rows(seed_items), _rows(existing_items)):
        for row in source_rows:
            key = _tx_key(row)
            for idx, old in enumerate(merged):
                if _tx_key(old) != key:
                    continue
                seed_newer = str(old.get("last_verified") or "") > str(row.get("last_verified") or "")
                base, top = (row, old) if seed_newer else (old, row)
                combined = copy.deepcopy(base)
                for field, value in top.items():  # 更晚核实的种子更正可以显式置空字段
                    if seed_newer or value not in (None, "", [], {}) or field not in combined:
                        combined[field] = copy.deepcopy(value)
                merged[idx] = combined
                break
            else:
                merged.append(copy.deepcopy(row))
    return sorted(merged, key=lambda row: (str(row.get("date") or ""), str(row.get("id") or "")), reverse=True)
def _fx_rate_map(fx_snapshot: Any) -> dict[str, float]:
    return {str(x.get("code")).upper(): float(x["usd_rate"]) for x in _rows(fx_snapshot) if x.get("code") and isinstance(x.get("usd_rate"), (int, float)) and x.get("usd_rate") > 0}
def _metric(row: dict, *keys: str) -> float | None:
    return next((value for value in (_num(row.get(key)) for key in keys) if value is not None), None)
def _official_market_rows(stats: dict) -> list[dict]:
    direct = _rows(stats.get("demand_markets")) or _rows(stats.get("markets"))
    if direct:
        return copy.deepcopy(direct)
    rows = []
    if _rows(stats.get("malaysia_arrivals")):
        rows.append({"iso": "MYS", "zh": "马来西亚", "arrivals_ytd_m": None, "arrivals_target_m": None, "china_arrivals_m": None, "hotel_metrics": None, "monthly_trend": [], "policy_note": "马来西亚官方月度入境序列已纳入；年度目标进度待月度种子底库补充。", "sources": [{"name": "马来西亚统计局（DOSM）", "date": None, "url": None}]})
    sg_rows = _rows(stats.get("singapore_hotel_stats"))
    if sg_rows:
        latest = sorted(sg_rows, key=lambda row: str(row.get("month") or row.get("date") or row.get("period") or ""))[-1]
        metrics = {"period": latest.get("month") or latest.get("date") or latest.get("period"), "scope": "官方公开口径", "currency": "SGD", "occupancy_pct": _metric(latest, "occupancy_pct", "occupancy"), "adr": _metric(latest, "adr", "adr_sgd"), "revpar": _metric(latest, "revpar", "revpar_sgd")}
        rows.append({"iso": "SGP", "zh": "新加坡", "arrivals_ytd_m": None, "arrivals_target_m": None, "china_arrivals_m": None, "hotel_metrics": metrics, "monthly_trend": [], "policy_note": "新加坡酒店经营官方统计已纳入；年度入境目标进度待月度种子底库补充。", "sources": [{"name": "新加坡旅游局 / 官方统计", "date": None, "url": None}]})
    return rows
def _fetch_macro_safe(offline: bool, editions: list[dict] | None = None) -> dict:
    if offline:
        for edition in reversed(editions or []):
            macro = (edition.get("operating_factors") or {}).get("macro") if isinstance(edition.get("operating_factors"), dict) else None
            if isinstance(macro, dict):
                return copy.deepcopy(macro)
        return {}
    try:
        from .macro import fetch_macro
        payload = fetch_macro()
        return payload if isinstance(payload, dict) else {}
    except Exception as exc:  # noqa: BLE001
        _log(f"  ⚠ 宏观数据不可得，使用种子/缓存口径：{exc}")
        return {}
def _fetch_official_stats_safe(offline: bool) -> dict:
    if offline:
        return {}
    try:
        from . import asean_stats  # type: ignore[import-not-found]
    except ImportError:
        return {}
    try:
        payload = asean_stats.fetch_asean_official_stats()
        return payload if isinstance(payload, dict) else {}
    except Exception as exc:  # noqa: BLE001
        _log(f"  ⚠ 东盟官方统计不可得，使用种子口径：{exc}")
        return {}
def _apply_llm_narrative(report: dict, payload: dict) -> None:
    """只接受 overview 文本更新，绝不接受 LLM 改数字、状态或交易字段。"""
    updates = payload.get("overview_updates") if isinstance(payload.get("overview_updates"), dict) else payload
    for section in SECTIONS:
        target = report.get(section)
        if not isinstance(target, dict) or not isinstance(updates, dict):
            continue
        value = updates.get(section)
        text = value.get("overview") if isinstance(value, dict) else updates.get(f"{section}_overview")
        if isinstance(text, str) and text.strip() and len(text) <= 1200:
            target["overview"] = text.strip()
def _llm_supplement(report: dict, editions: list[dict], month: str, no_llm: bool, offline: bool) -> None:
    if no_llm or offline:
        return
    try:
        from .industry import load_prompt
        from .llm import LLMClient
        llm = LLMClient(cache=True)
        if llm.offline:
            return
        prompt, version = load_prompt("monthly")
        daily = []
        for edition in editions[-12:]:
            summary = edition.get("summary") if isinstance(edition.get("summary"), dict) else {}
            daily.append({"edition": edition.get("edition"), "headline": summary.get("headline"), "overview": summary.get("overview"), "signings": [row.get("summary") for row in _rows(edition.get("signings_today"))[:8]]})
        user = json.dumps({"monthly_input": {"month": month, "cutoff_date": report.get("cutoff_date"), "market_stats": report.get("demand_performance"), "macro": report.get("macro_cost"), "pipeline": report.get("supply_pipeline"), "transactions": (report.get("investment_property") or {}).get("transactions"), "events": (report.get("events_calendar") or {}).get("items"), "jinjiang": report.get("jinjiang_focus"), "sources": report.get("sources_index"), "incremental_daily_editions": daily, "instruction": "基于增量日报做简短补充；数字、日期、交易与状态以输入为准"}}, ensure_ascii=False)
        payload = llm.chat_json(prompt, user, tag=f"monthly-{month}", prompt_version=version, fallback=dict)
        if isinstance(payload, dict):
            _apply_llm_narrative(report, payload)
    except FileNotFoundError:
        return
    except Exception as exc:  # noqa: BLE001
        _log(f"  ⚠ 月报 LLM 叙事补充失败，保留确定性底稿：{exc}")

def build_monthly_report(month: str, out_dir: str | Path, *, no_llm: bool = False, offline: bool = False) -> tuple[dict, list[dict]]:
    """构建并校验月度投研报告；不落盘。无种子、无 LLM、无网络时也能完整返回。"""
    _month_parts(month)
    out = Path(out_dir)
    seed = _load_seed(month)
    editions = _load_editions(out, month)
    signings = _collect_signings(out, editions)
    base = _base_report(month, editions, signings)
    report = copy.deepcopy(seed) if seed else base
    if seed:
        _fill_missing(report, base)
    report["month"] = month
    report.setdefault("schema_version", 1)
    report["generated_at"] = config.utc_now_iso()
    report.setdefault("cutoff_date", base["cutoff_date"])
    macro = _fetch_macro_safe(offline, editions)
    official = _fetch_official_stats_safe(offline)
    demand = report.setdefault("demand_performance", {})
    markets = _rows(demand.get("markets")) or (_official_market_rows(official) if official else [])
    demand["markets"] = enrich_demand_markets(markets, official)
    report["macro_cost"] = merge_macro_cost(report.get("macro_cost") or {}, macro, official)
    supply = report.setdefault("supply_pipeline", {})
    existing_watch_payload = _read_json(out / "watchlist.json")
    existing_watch = _rows(existing_watch_payload.get("items")) if isinstance(existing_watch_payload, dict) else []
    watchlist = normalize_watchlist(_rows(supply.get("watchlist_items")), existing_items=existing_watch, signings=signings)
    supply["watchlist_items"] = watchlist
    supply["city_supply_summary"] = compute_city_supply_summary(watchlist)
    if not supply.get("month_highlights"):
        supply["month_highlights"] = _month_highlights(_month_signings(signings, month))
    investment = report.setdefault("investment_property", {})
    existing_tx_payload = _read_json(out / "transactions.json")
    existing_tx = _rows(existing_tx_payload.get("items")) if isinstance(existing_tx_payload, dict) else []
    fx_rates = _fx_rate_map((report.get("macro_cost") or {}).get("fx_snapshot"))
    investment["transactions"] = enrich_transactions(_merge_transactions(_rows(investment.get("transactions")), existing_tx), fx_rates)
    _llm_supplement(report, editions, month, no_llm=no_llm, offline=offline)
    return validate_monthly_report(report)
def _monthly_index_entry(report: dict) -> dict:
    return {"month": report.get("month"), "title": report.get("title") or "东南亚市场洞察", "subtitle": report.get("subtitle") or "锦江酒店东南亚月度投研简报", "cutoff_date": report.get("cutoff_date"), "focus_trends": list(report.get("focus_trends") or []), "markets": list(report.get("markets") or DEFAULT_MARKETS), "path": f"data/monthly/{report.get('month')}.json"}

def publish_monthly_report(out_dir: str | Path, report: dict, catalog: dict | None = None) -> dict:
    """原子发布月报、观察名单、交易台账，并更新 index.json 的 monthly 索引。"""
    out = Path(out_dir)
    month = str(report.get("month") or "")
    _month_parts(month)
    generated_at = report.get("generated_at") or config.utc_now_iso()
    supply = report.get("supply_pipeline") if isinstance(report.get("supply_pipeline"), dict) else {}
    investment = report.get("investment_property") if isinstance(report.get("investment_property"), dict) else {}
    watchlist = _rows(supply.get("watchlist_items"))
    transactions = _rows(investment.get("transactions"))
    monthly_path = out / "monthly" / f"{month}.json"
    write_json_atomic(monthly_path, report)
    write_json_atomic(out / "watchlist.json", {"schema_version": 1, "updated_at": generated_at, "cutoff_date": report.get("cutoff_date"), "note": "已公布开业日期均为预估；本月无新消息项目沿用上月口径并标注日期未重新确认。", "total": len(watchlist), "items": watchlist})
    write_json_atomic(out / "transactions.json", {"schema_version": 1, "updated_at": generated_at, "note": "以上为公开披露的部分代表性交易案例，并非全市场交易总量统计。", "total": len(transactions), "items": transactions})
    if catalog is not None:
        write_json_atomic(out / "catalog.json", catalog)
    old_index = _read_json(out / "index.json")
    if not isinstance(old_index, dict):
        old_index = {}
    entry = _monthly_index_entry(report)
    monthly_rows = [row for row in _rows(old_index.get("monthly")) if row.get("month") != month]
    monthly_rows.append(entry)
    monthly_rows.sort(key=lambda row: str(row.get("month") or ""), reverse=True)
    editions = old_index.get("editions") if isinstance(old_index.get("editions"), list) else []
    weekly = old_index.get("weekly") if isinstance(old_index.get("weekly"), list) else []
    latest = old_index.get("latest") or (editions[0].get("edition") if editions and isinstance(editions[0], dict) else "")
    index = dict(old_index)
    index.update({"schema_version": 2, "latest": latest, "latest_monthly": month, "monthly": monthly_rows, "editions": editions, "weekly": weekly})
    write_json_atomic(out / "index.json", index)
    return {"month": month, "watchlist_total": len(watchlist), "transactions_total": len(transactions), "monthly_total": len(monthly_rows), "paths": {"monthly": monthly_path, "watchlist": out / "watchlist.json", "transactions": out / "transactions.json", "catalog": out / "catalog.json" if catalog is not None else None, "index": out / "index.json"}}
