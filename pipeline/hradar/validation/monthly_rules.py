"""锦江月度投研报告契约校验与确定性修辞净化。"""

from __future__ import annotations

import copy
import re
from typing import Any

from .monthly_checks import run_monthly_checks
from .normalizers import find_banlist, scrub_banlist

REQUIRED_SECTIONS = (
    "executive_summary",
    "demand_performance",
    "macro_cost",
    "competitive_landscape",
    "supply_pipeline",
    "investment_property",
    "risk_radar",
    "events_calendar",
    "jinjiang_focus",
)
WATCH_STATUSES = {"opened", "confirmed", "planned", "delayed", "tbd", "watching"}
SKIP_SCRUB_KEYS = {
    "id", "month", "date", "path", "url", "source_url", "iso", "country_iso", "currency",
    "status", "tier", "category", "key", "action", "deal_type", "deal_model", "severity",
    "signal", "stance", "driver_type", "target_section", "generated_at", "cutoff_date",
    "expected_open", "decision_date", "next_meeting_date", "start_date", "end_date", "effective_date",
}


def _issue(rule: str, severity: str, path: str, message: str, scope: str = "monthly") -> dict:
    return {"rule": rule, "scope": scope, "severity": severity, "path": path, "message": message}


def _rows(value: Any) -> list[dict]:
    return [row for row in value if isinstance(row, dict)] if isinstance(value, list) else []


def _taxonomy_for_banlist(banlist: list[str] | None) -> dict:
    if banlist is not None:
        return {"wording_banlist": [str(x) for x in banlist if str(x).strip()]}
    try:
        from ..industry import load_taxonomy

        taxonomy = load_taxonomy()
        return taxonomy if isinstance(taxonomy, dict) else {}
    except Exception:  # noqa: BLE001 - 校验器在配置缺失时仍用内置禁词表
        return {}


def _scrub_monthly_text(report: dict, taxonomy: dict) -> list[dict]:
    """递归清理展示文案；URL、日期、枚举与 id 不改。返回命中记录。"""
    findings: list[dict] = []

    def walk(value: Any, path: str, parent_key: str = "") -> Any:
        if isinstance(value, dict):
            for key, child in list(value.items()):
                value[key] = walk(child, f"{path}.{key}" if path else str(key), str(key))
            return value
        if isinstance(value, list):
            for idx, child in enumerate(value):
                value[idx] = walk(child, f"{path}[{idx}]", parent_key)
            return value
        if not isinstance(value, str) or parent_key in SKIP_SCRUB_KEYS:
            return value
        hits = find_banlist(value, taxonomy)
        if hits:
            findings.append({"path": path, "hits": hits})
            return scrub_banlist(value, taxonomy)
        return value

    walk(report, "$")
    return findings


def _residual_banlist(value: Any, taxonomy: dict, path: str = "$", parent_key: str = "") -> list[dict]:
    found: list[dict] = []
    if isinstance(value, dict):
        for key, child in value.items():
            found.extend(_residual_banlist(child, taxonomy, f"{path}.{key}" if path else str(key), str(key)))
    elif isinstance(value, list):
        for idx, child in enumerate(value):
            found.extend(_residual_banlist(child, taxonomy, f"{path}[{idx}]", parent_key))
    elif isinstance(value, str) and parent_key not in SKIP_SCRUB_KEYS:
        hits = find_banlist(value, taxonomy)
        if hits:
            found.append({"path": path, "hits": hits})
    return found


def validate_monthly_report(report: dict, banlist: list[str] | None = None) -> tuple[dict, list[dict]]:
    """返回 ``(cleaned_report, issues)``，不修改调用方对象。

    检查 9 个必选章节、两处免责声明、观察名单状态枚举，并先对标题党/AI 腔
    做确定性净化；净化后仍残留的禁词会报 error，成功替换的命中记 warning。
    """
    if not isinstance(report, dict):
        return report, [_issue("schema_required", "error", "$", "月报必须是 JSON 对象")]
    cleaned = copy.deepcopy(report)
    issues: list[dict] = []

    month = str(cleaned.get("month") or "")
    if not re.fullmatch(r"\d{4}-\d{2}", month):
        issues.append(_issue("month_format", "error", "month", f"month 必须是 YYYY-MM，当前为 {month!r}"))

    for section in REQUIRED_SECTIONS:
        if not isinstance(cleaned.get(section), dict):
            issues.append(_issue(
                "monthly_required_sections", "error", section,
                f"缺少必选章节或章节不是对象：{section}",
            ))

    demand = cleaned.get("demand_performance") if isinstance(cleaned.get("demand_performance"), dict) else {}
    if not str(demand.get("methodology_disclaimer") or "").strip():
        issues.append(_issue(
            "methodology_disclaimer", "error", "demand_performance.methodology_disclaimer",
            "需求表现章节必须保留统计口径免责声明",
        ))
    investment = cleaned.get("investment_property") if isinstance(cleaned.get("investment_property"), dict) else {}
    if not str(investment.get("disclaimer") or "").strip():
        issues.append(_issue(
            "investment_disclaimer", "error", "investment_property.disclaimer",
            "投资物业章节必须保留“非全市场交易总量”免责声明",
        ))

    supply = cleaned.get("supply_pipeline") if isinstance(cleaned.get("supply_pipeline"), dict) else {}
    for idx, row in enumerate(_rows(supply.get("watchlist_items"))):
        status = str(row.get("status") or "").strip().lower()
        if status not in WATCH_STATUSES:
            issues.append(_issue(
                "watchlist_status_enum", "error", f"supply_pipeline.watchlist_items[{idx}].status",
                f"观察名单状态 {row.get('status')!r} 非法；允许值：{sorted(WATCH_STATUSES)}",
                scope="watchlist",
            ))

    # 状态过期、品牌错配、已开业计入未来供应、交易换算算术
    issues.extend(run_monthly_checks(cleaned))

    taxonomy = _taxonomy_for_banlist(banlist)
    scrubbed = _scrub_monthly_text(cleaned, taxonomy)
    for hit in scrubbed[:30]:
        issues.append(_issue(
            "banlist_wording_scrubbed", "warning", hit["path"],
            f"已自动净化标题党/AI 腔词：{hit['hits']!r}", scope="text",
        ))
    for hit in _residual_banlist(cleaned, taxonomy)[:30]:
        issues.append(_issue(
            "no_banlist_wording", "error", hit["path"],
            f"残留标题党/AI 腔词：{hit['hits']!r}", scope="text",
        ))
    return cleaned, issues
