"""数据契约结构校验。

只使用确定性检查：_REQUIRED 字段、枚举值、固定经营因子键。
返回的 dict 不含规则编号，由 rules.py 包装成统一 issue。
"""

from __future__ import annotations

import re

from typing import Any, Iterable

CATEGORY_VALUES = {"signing", "competitor", "operating", "outbound", "market_data"}
HEAT_TREND_VALUES = {"up", "down", "flat", "new", "unknown"}
EVIDENCE_LEVEL_VALUES = {"strong", "moderate", "weak"}
ACTION_VALUES = {"signing", "opening", "conversion", "jv", "acquisition"}
DEAL_MODEL_VALUES = {"new_build", "conversion", "franchise", "management", "jv", "partnership", "undisclosed"}
TIER_VALUES = {"luxury", "upper_upscale", "upscale", "midscale", "economy", "lifestyle", "serviced_apt"}
GROUP_CAMP_VALUES = {"global", "sea_local", "china"}
SOURCE_TIER_VALUES = {"T1", "T2", "T3"}
FACTOR_SIGNAL_VALUES = {"positive", "negative", "mixed", "neutral"}
FIXED_FACTOR_KEYS = (
    "visa_demand",
    "aviation",
    "revpar_pricing",
    "cost_fx",
    "policy_labor",
    "channel_tech",
)

LATEST_REQUIRED = (
    "schema_version",
    "edition",
    "generated_at",
    "window_hours",
    "summary",
    "stories",
    "signings_today",
    "operating_factors",
    "outbound_insights",
    "map_highlights",
    "source_health",
)
STORY_REQUIRED = (
    "id",
    "event_key",
    "title",
    "summary",
    "category",
    "importance",
    "heat",
    "heat_trend",
    "sea_relevance",
    "evidence_level",
    "country_iso",
    "country_zh",
    "city",
    "lat",
    "lng",
    "groups",
    "brands",
    "published_at",
    "sources",
)
SIGNING_REQUIRED = (
    "id",
    "date",
    "story_id",
    "group_id",
    "group_name",
    "group_camp",
    "brand",
    "tier",
    "action",
    "deal_model",
    "country_iso",
    "country_zh",
    "city",
    "lat",
    "lng",
    "rooms",
    "rooms_text",
    "properties_count",
    "summary",
    "source_name",
    "source_url",
)
INSIGHT_REQUIRED = ("id", "title", "thesis", "action_for_china", "risk_watch", "anchored_story_ids", "countries")
CATALOG_REQUIRED = ("schema_version", "updated_at", "data_note", "tiers", "groups", "brands")
CATALOG_GROUP_REQUIRED = (
    "id",
    "name_zh",
    "name_en",
    "camp",
    "hq_country",
    "hq_iso",
    "global_properties",
    "global_rooms",
    "as_of",
    "source",
)
CATALOG_BRAND_REQUIRED = ("id", "name_zh", "name_en", "group_id", "group_name", "camp", "tier", "positioning")


def _err(errors: list[dict], path: str, message: str, severity: str = "error") -> None:
    errors.append({"path": path, "message": message, "severity": severity})


def _missing(obj: dict, keys: Iterable[str], path: str, errors: list[dict]) -> None:
    for key in keys:
        if key not in obj:
            _err(errors, f"{path}.{key}" if path else key, "缺少必需字段")


def _enum(value: Any, allowed: set[str], path: str, errors: list[dict], allow_none: bool = False) -> None:
    if value is None and allow_none:
        return
    if value not in allowed:
        _err(errors, path, f"枚举值 {value!r} 无效，允许值：{sorted(allowed)}")


def _list_of_dicts(value: Any, path: str, errors: list[dict]) -> list[dict]:
    if not isinstance(value, list):
        _err(errors, path, "必须是数组")
        return []
    rows: list[dict] = []
    for idx, row in enumerate(value):
        if isinstance(row, dict):
            rows.append(row)
        else:
            _err(errors, f"{path}[{idx}]", "必须是对象")
    return rows


def validate_latest_contract(edition: dict) -> list[dict]:
    """校验 latest.json / editions/YYYY-MM-DD.json 的契约结构。"""
    errors: list[dict] = []
    if not isinstance(edition, dict):
        return [{"path": "$", "message": "版次必须是 JSON 对象", "severity": "error"}]

    _missing(edition, LATEST_REQUIRED, "", errors)
    if "schema_version" in edition and edition.get("schema_version") != 1:
        _err(errors, "schema_version", "schema_version 必须为 1")

    summary = edition.get("summary")
    if isinstance(summary, dict):
        _missing(summary, ("headline", "overview", "metrics"), "summary", errors)
        metrics = summary.get("metrics")
        if isinstance(metrics, dict):
            _missing(
                metrics,
                ("stories_count", "sea_stories_count", "new_signings_count", "operating_signals_count", "sources_ok", "sources_total"),
                "summary.metrics",
                errors,
            )
        elif "metrics" in summary:
            _err(errors, "summary.metrics", "必须是对象")
    elif "summary" in edition:
        _err(errors, "summary", "必须是对象")

    stories = _list_of_dicts(edition.get("stories", []), "stories", errors) if "stories" in edition else []
    for idx, story in enumerate(stories):
        path = f"stories[{idx}]"
        _missing(story, STORY_REQUIRED, path, errors)
        _enum(story.get("category"), CATEGORY_VALUES, f"{path}.category", errors)
        _enum(story.get("heat_trend"), HEAT_TREND_VALUES, f"{path}.heat_trend", errors)
        _enum(story.get("evidence_level"), EVIDENCE_LEVEL_VALUES, f"{path}.evidence_level", errors)
        _enum(story.get("tier"), TIER_VALUES, f"{path}.tier", errors, allow_none=True)
        if story.get("factor") is not None:
            _enum(story.get("factor"), set(FIXED_FACTOR_KEYS), f"{path}.factor", errors)
        for sidx, source in enumerate(_list_of_dicts(story.get("sources", []), f"{path}.sources", errors)):
            if "tier" in source:
                _enum(source.get("tier"), SOURCE_TIER_VALUES, f"{path}.sources[{sidx}].tier", errors)

    signings = _list_of_dicts(edition.get("signings_today", []), "signings_today", errors) if "signings_today" in edition else []
    for idx, signing in enumerate(signings):
        path = f"signings_today[{idx}]"
        _missing(signing, SIGNING_REQUIRED, path, errors)
        _enum(signing.get("group_camp"), GROUP_CAMP_VALUES, f"{path}.group_camp", errors)
        _enum(signing.get("tier"), TIER_VALUES, f"{path}.tier", errors)
        _enum(signing.get("action"), ACTION_VALUES, f"{path}.action", errors)
        _enum(signing.get("deal_model"), DEAL_MODEL_VALUES, f"{path}.deal_model", errors)

    factors = edition.get("operating_factors")
    if isinstance(factors, dict):
        rows = _list_of_dicts(factors.get("factors", []), "operating_factors.factors", errors)
        for idx, factor in enumerate(rows):
            path = f"operating_factors.factors[{idx}]"
            _missing(factor, ("key", "label", "signal", "summary", "story_ids"), path, errors)
            _enum(factor.get("key"), set(FIXED_FACTOR_KEYS), f"{path}.key", errors)
            _enum(factor.get("signal"), FACTOR_SIGNAL_VALUES, f"{path}.signal", errors)
    elif "operating_factors" in edition:
        _err(errors, "operating_factors", "必须是对象")

    insights = _list_of_dicts(edition.get("outbound_insights", []), "outbound_insights", errors) if "outbound_insights" in edition else []
    for idx, insight in enumerate(insights):
        _missing(insight, INSIGHT_REQUIRED, f"outbound_insights[{idx}]", errors)

    highlights = edition.get("map_highlights")
    if isinstance(highlights, dict):
        corridors = _list_of_dicts(highlights.get("corridors", []), "map_highlights.corridors", errors)
        for idx, corridor in enumerate(corridors):
            if "group_camp" in corridor:
                _enum(corridor.get("group_camp"), GROUP_CAMP_VALUES, f"map_highlights.corridors[{idx}].group_camp", errors)
    elif "map_highlights" in edition:
        _err(errors, "map_highlights", "必须是对象")
    return errors


def validate_catalog_contract(catalog: dict) -> list[dict]:
    """校验 catalog.json 慢变量底库的契约结构。"""
    errors: list[dict] = []
    if not isinstance(catalog, dict):
        return [{"path": "$", "message": "catalog 必须是 JSON 对象", "severity": "error"}]
    _missing(catalog, CATALOG_REQUIRED, "", errors)
    if "schema_version" in catalog and catalog.get("schema_version") != 1:
        _err(errors, "schema_version", "schema_version 必须为 1")

    for idx, tier in enumerate(_list_of_dicts(catalog.get("tiers", []), "tiers", errors)):
        _missing(tier, ("key", "label", "order"), f"tiers[{idx}]", errors)
        _enum(tier.get("key"), TIER_VALUES, f"tiers[{idx}].key", errors)
    for idx, group in enumerate(_list_of_dicts(catalog.get("groups", []), "groups", errors)):
        _missing(group, CATALOG_GROUP_REQUIRED, f"groups[{idx}]", errors)
        _enum(group.get("camp"), GROUP_CAMP_VALUES, f"groups[{idx}].camp", errors)
        as_of = str(group.get("as_of") or "")
        if re.search(r"Q[1-4]", as_of) and re.search(r"年报|年末|20\d{2}年底", as_of):  # 同一行混用年报与季报期数
            errors.append({"path": f"groups[{idx}].as_of", "severity": "warning",
                           "message": f"{group.get('id')} 规模口径混用不同期数：{as_of}"})
    for idx, brand in enumerate(_list_of_dicts(catalog.get("brands", []), "brands", errors)):
        _missing(brand, CATALOG_BRAND_REQUIRED, f"brands[{idx}]", errors)
        _enum(brand.get("camp"), GROUP_CAMP_VALUES, f"brands[{idx}].camp", errors)
        _enum(brand.get("tier"), TIER_VALUES, f"brands[{idx}].tier", errors)
    return errors
