"""版次数据的确定性修复器。

这些修复全部在规则检查之前执行：标题党/AI 腔净化、故事去重、数值钳制、
来源权威度排序、指标重算、失效启示锚点清理。纯标准库、无 LLM。
"""

from __future__ import annotations

import re
from typing import Any

# 顺序在替换时按长度重排；替换词尽量保守，不改变事实含义。
BANLIST_REPLACEMENTS = {
    "震撼来袭": "落地",
    "引发广泛关注": "受到关注",
    "引发热议": "受到关注",
    "全网刷屏": "受到关注",
    "颠覆行业": "改变行业格局",
    "史诗级": "大规模",
    "史无前例": "罕见",
    "重磅": "",
    "炸裂": "亮眼",
    "引爆": "带动",
    "震惊": "引发关注",
    "劲爆": "",
    "燃爆": "带动",
    "王炸": "",
    "霸屏": "",
    "刷屏": "受到关注",
    "出圈": "受到关注",
    "不容错过": "",
    "疯了": "",
    "爆了": "大幅增长",
    "值得注意的是": "",
    "综上所述": "",
    "总而言之": "",
    "材料未提供": "",
    "根据材料": "",
    "根据提供的材料": "",
    "令人瞩目": "引人关注",
    "炸场": "表现突出",
    "逆天": "罕见",
    "封神": "领先",
    "天花板": "高点",
    "现象级": "代表性",
    "疯狂": "大幅",
    "震撼": "引人关注",
    "爆款": "热门",
    "火力全开": "加速推进",
    "卷王": "领先者",
    "遥遥领先": "明显领先",
    "一骑绝尘": "保持领先",
    "惊艳": "表现亮眼",
    "空前": "罕见",
    "改写格局": "改变格局",
    "重磅来袭": "落地",
    "强势霸屏": "受到关注",
    "沸腾": "升温",
    "狂欢": "升温",
    "巨震": "剧烈波动",
    "秒杀": "超过",
    "game-changer": "关键变量",
    "game changer": "关键变量",
    "unprecedented": "罕见",
    "skyrocket": "快速上升",
    "skyrockets": "快速上升",
    "explosive growth": "快速增长",
    "revolutionize": "改变",
    "revolutionizing": "改变",
    "jaw-dropping": "显著",
    "mind-blowing": "显著",
}
BANLIST_TERMS = tuple(sorted(BANLIST_REPLACEMENTS, key=len, reverse=True))
BANLIST_RE = re.compile("|".join(re.escape(term) for term in BANLIST_TERMS))

TIER_RANK = {"T1": 0, "T2": 1, "T3": 2}
SEA_COUNTRY_ISOS = frozenset({"BRN", "KHM", "IDN", "LAO", "MYS", "MMR", "PHL", "SGP", "THA", "TLS", "VNM"})
CLAMP_FIELDS = ("importance", "heat", "sea_relevance")


def banlist_terms(taxonomy: dict | None = None) -> tuple[str, ...]:
    """内置禁词 + industry/taxonomy.json 的 wording_banlist。"""
    terms = set(BANLIST_TERMS)
    if isinstance(taxonomy, dict) and isinstance(taxonomy.get("wording_banlist"), list):
        terms.update(str(term) for term in taxonomy["wording_banlist"] if str(term).strip())
    return tuple(sorted(terms, key=len, reverse=True))


def _banlist_re(taxonomy: dict | None = None) -> re.Pattern:
    return re.compile("|".join(re.escape(term) for term in banlist_terms(taxonomy)), re.I)


def find_banlist(text: str, taxonomy: dict | None = None) -> list[str]:
    """返回文本中仍残留的标题党/AI 腔词。"""
    if not isinstance(text, str):
        return []
    terms = banlist_terms(taxonomy)
    order = {term.lower(): idx for idx, term in enumerate(terms)}
    hits = {m.group(0) for m in _banlist_re(taxonomy).finditer(text)}
    return sorted(hits, key=lambda term: (order.get(term.lower(), len(order)), term))


def scrub_banlist(text: str, taxonomy: dict | None = None) -> str:
    """删除或替换标题党词，并清理因此产生的空格与标点粘连。"""
    if not isinstance(text, str) or not text:
        return text

    def replacement(match: re.Match) -> str:
        term = match.group(0)
        return BANLIST_REPLACEMENTS.get(term, BANLIST_REPLACEMENTS.get(term.lower(), ""))

    out = _banlist_re(taxonomy).sub(replacement, text)
    out = re.sub(r"[ \t]+", " ", out)
    out = re.sub(r"\s+([，。！？；：、,.!?;:])", r"\1", out)
    out = re.sub(r"([（(])\s+", r"\1", out)
    out = re.sub(r"\s+([）)])", r"\1", out)
    out = re.sub(r"([，。！？；：])\1+", r"\1", out)
    out = re.sub(r"^[\s，。！？；：、,.!?;:]+|[\s，、,;:]+$", "", out)
    return out.strip()


def _scrub_string_list(values: Any, taxonomy: dict | None = None) -> None:
    if isinstance(values, list):
        for idx, value in enumerate(values):
            if isinstance(value, str):
                values[idx] = scrub_banlist(value, taxonomy)


def scrub_display_text(edition: dict, taxonomy: dict | None = None) -> None:
    """只清理给人看的生成文案；sources[].title 是原文题名，保持原样便于溯源。"""
    summary = edition.get("summary")
    if isinstance(summary, dict):
        for field in ("headline", "overview"):
            if isinstance(summary.get(field), str):
                summary[field] = scrub_banlist(summary[field], taxonomy)

    for story in edition.get("stories") or []:
        if not isinstance(story, dict):
            continue
        for field in ("title", "summary", "outbound_angle"):
            if isinstance(story.get(field), str):
                story[field] = scrub_banlist(story[field], taxonomy)
        _scrub_string_list(story.get("key_facts"), taxonomy)

    for signing in edition.get("signings_today") or []:
        if isinstance(signing, dict) and isinstance(signing.get("summary"), str):
            signing["summary"] = scrub_banlist(signing["summary"], taxonomy)

    factors = edition.get("operating_factors")
    if isinstance(factors, dict):
        if isinstance(factors.get("overview"), str):
            factors["overview"] = scrub_banlist(factors["overview"], taxonomy)
        for factor in factors.get("factors") or []:
            if isinstance(factor, dict) and isinstance(factor.get("summary"), str):
                factor["summary"] = scrub_banlist(factor["summary"], taxonomy)

    for insight in edition.get("outbound_insights") or []:
        if not isinstance(insight, dict):
            continue
        for field in ("title", "thesis", "action_for_china", "risk_watch"):
            if isinstance(insight.get(field), str):
                insight[field] = scrub_banlist(insight[field], taxonomy)


def _clamp_number(value: Any) -> Any:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return value
    clamped = min(100, max(0, value))
    if isinstance(value, int):
        return int(clamped)
    return clamped


def clamp_story_scores(edition: dict) -> None:
    for story in edition.get("stories") or []:
        if not isinstance(story, dict):
            continue
        for field in CLAMP_FIELDS:
            if field in story:
                story[field] = _clamp_number(story[field])


ROOMS_PENDING = "房量待核实"  # 抽取不到 ≠ 公开未披露，不能写成“未披露”


def normalize_room_fields(edition: dict) -> None:
    """缺失房量统一落成 rooms=null、rooms_text=房量待核实。"""
    for signing in edition.get("signings_today") or []:
        if not isinstance(signing, dict):
            continue
        rooms = signing.get("rooms")
        if rooms in (None, ""):
            signing["rooms"] = None
            if not signing.get("rooms_text") or signing.get("rooms_text") == "未披露":
                signing["rooms_text"] = ROOMS_PENDING
        elif not signing.get("rooms_text"):
            signing["rooms_text"] = f"{rooms}间"


def cap_aggregator_evidence(edition: dict) -> None:
    """来源全是未解析的 Google News 跳转链接时，证据等级不得高于 weak。"""
    for story in edition.get("stories") or []:
        if not isinstance(story, dict):
            continue
        sources = [s for s in story.get("sources") or [] if isinstance(s, dict)]
        if sources and all(_aggregator_only(s) for s in sources) and story.get("evidence_level") != "weak":
            story["evidence_level"] = "weak"


def _aggregator_only(source: dict) -> bool:
    if source.get("link_status") == "resolved":
        return False
    return "news.google.com" in str(source.get("url") or "").lower()


def sort_story_sources(edition: dict) -> None:
    for story in edition.get("stories") or []:
        if not isinstance(story, dict) or not isinstance(story.get("sources"), list):
            continue
        indexed = list(enumerate(story["sources"]))
        indexed.sort(key=lambda pair: (TIER_RANK.get((pair[1] or {}).get("tier"), 9), pair[0]))
        story["sources"] = [row for _, row in indexed]


def deduplicate_stories(edition: dict) -> None:
    """按 id / event_key 去重，并把后续引用重定向到保留下来的故事 id。"""
    stories = edition.get("stories")
    if not isinstance(stories, list):
        return
    seen_ids: set[str] = set()
    seen_events: set[str] = set()
    kept: list[dict] = []
    remap: dict[str, str] = {}

    for row in stories:
        if not isinstance(row, dict):
            kept.append(row)
            continue
        sid = str(row.get("id") or "")
        event = str(row.get("event_key") or "")
        duplicate = (sid and sid in seen_ids) or (event and event in seen_events)
        if duplicate:
            canonical = next((s.get("id") for s in kept if isinstance(s, dict) and (s.get("id") == sid or s.get("event_key") == event)), None)
            if sid and canonical:
                remap[sid] = canonical
            continue
        kept.append(row)
        if sid:
            seen_ids.add(sid)
        if event:
            seen_events.add(event)
    edition["stories"] = kept
    if not remap:
        return

    def mapped(value: Any) -> Any:
        return remap.get(value, value)

    for signing in edition.get("signings_today") or []:
        if isinstance(signing, dict) and signing.get("story_id") in remap:
            signing["story_id"] = mapped(signing.get("story_id"))
    factors = edition.get("operating_factors")
    if isinstance(factors, dict):
        for factor in factors.get("factors") or []:
            if isinstance(factor, dict) and isinstance(factor.get("story_ids"), list):
                factor["story_ids"] = [mapped(x) for x in factor["story_ids"]]
    for insight in edition.get("outbound_insights") or []:
        if isinstance(insight, dict) and isinstance(insight.get("anchored_story_ids"), list):
            insight["anchored_story_ids"] = [mapped(x) for x in insight["anchored_story_ids"]]
    highlights = edition.get("map_highlights")
    if isinstance(highlights, dict):
        for corridor in highlights.get("corridors") or []:
            if isinstance(corridor, dict) and corridor.get("story_id") in remap:
                corridor["story_id"] = mapped(corridor.get("story_id"))


def drop_invalid_insight_anchors(edition: dict) -> None:
    story_ids = {s.get("id") for s in edition.get("stories") or [] if isinstance(s, dict) and s.get("id")}
    for insight in edition.get("outbound_insights") or []:
        if not isinstance(insight, dict) or not isinstance(insight.get("anchored_story_ids"), list):
            continue
        insight["anchored_story_ids"] = [sid for sid in insight["anchored_story_ids"] if sid in story_ids]


def sea_country_isos(taxonomy: dict | None = None) -> frozenset[str]:
    """默认东盟 ISO3 集合，并并入 taxonomy 中标记为东南亚的国家。"""
    values = set(SEA_COUNTRY_ISOS)
    if isinstance(taxonomy, dict):
        for key in ("sea_country_isos", "sea_countries", "sea_iso3"):
            raw = taxonomy.get(key)
            if isinstance(raw, (list, tuple, set)):
                values.update(str(x.get("iso") or x.get("iso3") or x.get("code")).upper() if isinstance(x, dict) else str(x).upper() for x in raw)
        for row in taxonomy.get("countries") or []:
            if not isinstance(row, dict):
                continue
            iso = str(row.get("iso") or row.get("iso3") or row.get("code") or "").upper()
            region = str(row.get("region") or "").lower()
            if iso and (row.get("sea") is True or region in {"sea", "southeast_asia", "asean"}):
                values.add(iso)
    return frozenset(v for v in values if v and v != "NONE")


def compute_metrics(edition: dict, taxonomy: dict | None = None) -> dict[str, int]:
    """从实际数组确定性重算四个核心指标。"""
    stories = [s for s in edition.get("stories") or [] if isinstance(s, dict)]
    signings = [s for s in edition.get("signings_today") or [] if isinstance(s, dict)]
    sea_isos = sea_country_isos(taxonomy)
    def relevance(value: Any) -> float:
        try:
            return float(value or 0)
        except (TypeError, ValueError):
            return 0.0

    return {
        "stories_count": len(stories),
        "sea_stories_count": sum(
            1 for s in stories
            if str(s.get("country_iso") or "").upper() in sea_isos or relevance(s.get("sea_relevance")) >= 70
        ),
        "new_signings_count": len(signings),
        "operating_signals_count": sum(1 for s in stories if s.get("category") == "operating" or s.get("factor")),
    }


def recompute_summary_metrics(edition: dict, taxonomy: dict | None = None) -> None:
    summary = edition.setdefault("summary", {})
    if not isinstance(summary, dict):
        summary = {}
        edition["summary"] = summary
    metrics = summary.setdefault("metrics", {})
    if not isinstance(metrics, dict):
        metrics = {}
        summary["metrics"] = metrics
    metrics.update(compute_metrics(edition, taxonomy))


def normalize_edition(edition: dict, taxonomy: dict | None = None) -> dict:
    """按固定顺序执行全部确定性修复（就地修改并返回同一个对象）。"""
    if not isinstance(edition, dict):
        return edition
    scrub_display_text(edition, taxonomy)
    deduplicate_stories(edition)
    clamp_story_scores(edition)
    normalize_room_fields(edition)
    cap_aggregator_evidence(edition)
    sort_story_sources(edition)
    drop_invalid_insight_anchors(edition)
    recompute_summary_metrics(edition, taxonomy)
    return edition
