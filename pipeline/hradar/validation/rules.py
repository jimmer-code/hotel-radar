"""hotel-radar 语义与契约事实闸门规则表。

每条规则是显式注册的纯函数，不读写外部状态、不调用 LLM。
issue 统一为 {rule, scope, severity, path, message}。
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Callable
from urllib.parse import urlparse

from .normalizers import compute_metrics, find_banlist
from .schema import FIXED_FACTOR_KEYS, validate_latest_contract


def issue(rule: str, scope: str, severity: str, path: str, message: str) -> dict:
    return {"rule": rule, "scope": scope, "severity": severity, "path": path, "message": message}


def _is_num(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _rows(value: Any) -> list[dict]:
    return [row for row in value or [] if isinstance(row, dict)] if isinstance(value, list) else []


# ---------------------------------------------------------------- 单条规则
def _check_schema(edition: dict, context: dict) -> list[dict]:
    return [
        issue("schema_required", "edition", err.get("severity", "error"), err["path"], err["message"])
        for err in validate_latest_contract(edition)
    ]


def _check_unique_ids(edition: dict, context: dict) -> list[dict]:
    out: list[dict] = []
    for collection, label in (("stories", "故事"), ("signings_today", "签约")):
        seen: dict[str, int] = {}
        for idx, row in enumerate(_rows(edition.get(collection))):
            rid = row.get("id")
            if not rid:
                continue
            rid = str(rid)
            if rid in seen:
                out.append(issue("unique_story_ids", "edition", "error", f"{collection}[{idx}].id",
                                 f"{label} id {rid!r} 与 {collection}[{seen[rid]}] 重复"))
            else:
                seen[rid] = idx
    return out


def _coordinate_issue(path: str, field: str, value: Any) -> dict | None:
    if value is None:
        return None
    if not _is_num(value):
        return issue("valid_coordinates", "edition", "error", f"{path}.{field}", f"坐标必须是数字，当前为 {value!r}")
    limit = 90 if field.endswith("lat") or field == "lat" else 180
    if abs(float(value)) > limit:
        return issue("valid_coordinates", "edition", "error", f"{path}.{field}", f"坐标 {value!r} 超出 [-{limit}, {limit}] 范围")
    return None


def _check_coordinates(edition: dict, context: dict) -> list[dict]:
    out: list[dict] = []
    def add(path: str, row: dict, fields: tuple[str, ...]) -> None:
        for field in fields:
            problem = _coordinate_issue(path, field, row.get(field))
            if problem:
                out.append(problem)

    for idx, story in enumerate(_rows(edition.get("stories"))):
        add(f"stories[{idx}]", story, ("lat", "lng", "origin_lat", "origin_lng"))
    for idx, signing in enumerate(_rows(edition.get("signings_today"))):
        add(f"signings_today[{idx}]", signing, ("lat", "lng", "origin_lat", "origin_lng"))
    highlights = edition.get("map_highlights") if isinstance(edition.get("map_highlights"), dict) else {}
    for idx, corridor in enumerate(_rows(highlights.get("corridors"))):
        add(f"map_highlights.corridors[{idx}]", corridor, ("from_lat", "from_lng", "to_lat", "to_lng"))
    return out


def _valid_http_url(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    parsed = urlparse(value)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def _check_story_sources(edition: dict, context: dict) -> list[dict]:
    out: list[dict] = []
    for idx, story in enumerate(_rows(edition.get("stories"))):
        sources = story.get("sources")
        valid = any(_valid_http_url(row.get("url")) for row in _rows(sources))
        if not valid:
            out.append(issue("story_has_source", "story", "error", f"stories[{idx}].sources",
                             f"故事 {story.get('id') or idx} 至少需要 1 个带有效 http(s) URL 的来源"))
    return out


def _check_signing_story_link(edition: dict, context: dict) -> list[dict]:
    story_ids = {str(s.get("id")) for s in _rows(edition.get("stories")) if s.get("id")}
    out: list[dict] = []
    for idx, signing in enumerate(_rows(edition.get("signings_today"))):
        sid = signing.get("story_id")
        if not sid or str(sid) not in story_ids:
            out.append(issue("signing_story_link", "signing", "error", f"signings_today[{idx}].story_id",
                             f"签约 {signing.get('id') or idx} 指向不存在的故事 {sid!r}"))
    return out


def _check_insight_anchors(edition: dict, context: dict) -> list[dict]:
    story_ids = {str(s.get("id")) for s in _rows(edition.get("stories")) if s.get("id")}
    out: list[dict] = []
    for idx, insight in enumerate(_rows(edition.get("outbound_insights"))):
        anchors = insight.get("anchored_story_ids")
        path = f"outbound_insights[{idx}].anchored_story_ids"
        if not isinstance(anchors, list) or not anchors:
            out.append(issue("insight_anchors_valid", "insight", "error", path,
                             f"出海启示 {insight.get('id') or idx} 没有 anchored_story_ids"))
            continue
        invalid = [sid for sid in anchors if str(sid) not in story_ids]
        valid_count = len(anchors) - len(invalid)
        if invalid:
            out.append(issue("insight_anchors_valid", "insight", "error", path,
                             f"出海启示 {insight.get('id') or idx} 含不存在的故事锚点 {invalid!r}"))
        if valid_count == 0:
            out.append(issue("insight_anchors_valid", "insight", "error", path,
                             f"出海启示 {insight.get('id') or idx} 至少需要 1 个有效故事锚点"))
    return out


def _check_six_operating_factors(edition: dict, context: dict) -> list[dict]:
    factors_obj = edition.get("operating_factors") if isinstance(edition.get("operating_factors"), dict) else {}
    factors = _rows(factors_obj.get("factors"))
    keys = [f.get("key") for f in factors]
    missing = [key for key in FIXED_FACTOR_KEYS if key not in keys]
    duplicated = sorted({key for key in keys if key and keys.count(key) > 1})
    out: list[dict] = []
    if missing:
        out.append(issue("six_operating_factors", "edition", "error", "operating_factors.factors",
                         f"缺少固定经营因子：{missing!r}"))
    if duplicated:
        out.append(issue("six_operating_factors", "edition", "error", "operating_factors.factors",
                         f"固定经营因子重复：{duplicated!r}"))
    return out


def _check_no_banlist(edition: dict, context: dict) -> list[dict]:
    targets: list[tuple[str, Any]] = []
    summary = edition.get("summary") if isinstance(edition.get("summary"), dict) else {}
    targets.append(("summary.headline", summary.get("headline")))
    for idx, story in enumerate(_rows(edition.get("stories"))):
        targets.append((f"stories[{idx}].title", story.get("title")))
        targets.append((f"stories[{idx}].summary", story.get("summary")))
    for idx, signing in enumerate(_rows(edition.get("signings_today"))):
        targets.append((f"signings_today[{idx}].summary", signing.get("summary")))
    factors_obj = edition.get("operating_factors") if isinstance(edition.get("operating_factors"), dict) else {}
    targets.append(("operating_factors.overview", factors_obj.get("overview")))
    for idx, factor in enumerate(_rows(factors_obj.get("factors"))):
        targets.append((f"operating_factors.factors[{idx}].summary", factor.get("summary")))
    for idx, insight in enumerate(_rows(edition.get("outbound_insights"))):
        targets.append((f"outbound_insights[{idx}].title", insight.get("title")))
        targets.append((f"outbound_insights[{idx}].thesis", insight.get("thesis")))

    out: list[dict] = []
    for path, text in targets:
        hits = find_banlist(text, context.get("taxonomy")) if isinstance(text, str) else []
        if hits:
            out.append(issue("no_banlist_wording", "text", "error", path,
                             f"残留标题党/AI 腔词：{hits!r}"))
    return out


_EN_WORDS = {
    1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten",
    11: "eleven", 12: "twelve", 13: "thirteen", 14: "fourteen", 15: "fifteen", 16: "sixteen", 17: "seventeen",
    18: "eighteen", 19: "nineteen", 20: "twenty",
}
_CN_DIGITS = "零一二三四五六七八九"


def _chinese_small_number(n: int) -> str | None:
    if n < 0 or n > 99:
        return None
    if n < 10:
        return _CN_DIGITS[n]
    if n == 10:
        return "十"
    if n < 20:
        return "十" + _CN_DIGITS[n % 10]
    tens, ones = divmod(n, 10)
    return _CN_DIGITS[tens] + "十" + (_CN_DIGITS[ones] if ones else "")


def _number_appears(text: str, value: int) -> bool:
    """数字在证据文本中出现；带千分位、英文/中文小数字也算。"""
    normalized = (text or "").lower().replace(",", "")
    if re.search(rf"(?<!\d){re.escape(str(value))}(?!\d)", normalized):
        return True
    if value in _EN_WORDS and re.search(rf"\b{_EN_WORDS[value]}\b", normalized):
        return True
    chinese = _chinese_small_number(value)
    if chinese and chinese in normalized:
        return True
    if value < 1000 and value % 100 == 0 and value >= 100:
        hundred = value // 100
        for word in (_CN_DIGITS[hundred] + "百", "两百" if hundred == 2 else ""):
            if word and word in normalized:
                return True
    return False


def _evidence_text(row: dict) -> str:
    parts: list[str] = []
    for key in ("headline", "title", "text", "content", "summary", "body", "excerpt", "description", "raw_text",
                "full_text"):
        value = row.get(key)
        if isinstance(value, str):
            parts.append(value)
    return "\n".join(parts)


def _matching_evidence(story: dict | None, pool: list[dict]) -> str:
    if not story:
        return ""
    sid = str(story.get("id") or "")
    event = str(story.get("event_key") or "")
    urls = {str(src.get("url")) for src in _rows(story.get("sources")) if src.get("url")}
    parts: list[str] = []
    for row in pool:
        if not isinstance(row, dict):
            continue
        row_story = str(row.get("story_id") or row.get("story") or "")
        row_event = str(row.get("event_key") or "")
        row_urls = {str(row.get(key)) for key in ("url", "source_url", "canonical_url") if row.get(key)}
        if (sid and row_story == sid) or (event and row_event == event) or bool(row_urls & urls):
            parts.append(_evidence_text(row))
    return "\n".join(parts)


def _check_numeric_grounding(edition: dict, context: dict) -> list[dict]:
    pool = context.get("raw_evidence_pool")
    if pool is None:
        return []
    pool = pool if isinstance(pool, list) else []
    stories = {str(s.get("id")): s for s in _rows(edition.get("stories")) if s.get("id")}
    out: list[dict] = []
    for idx, signing in enumerate(_rows(edition.get("signings_today"))):
        story = stories.get(str(signing.get("story_id") or ""))
        evidence = _matching_evidence(story, pool)
        checks: list[tuple[str, Any, int]] = []
        if _is_num(signing.get("rooms")) and signing["rooms"] >= 50:
            checks.append(("rooms", signing["rooms"], 50))
        if _is_num(signing.get("properties_count")) and signing["properties_count"] >= 2:
            checks.append(("properties_count", signing["properties_count"], 2))
        for field, raw_value, threshold in checks:
            value = int(raw_value)
            path = f"signings_today[{idx}].{field}"
            label = "客房数" if field == "rooms" else "项目数"
            if not evidence.strip():
                out.append(issue("numeric_grounding", "signing", "warning", path,
                                 f"{label} {value} 已提供证据池，但找不到关联故事原文可核对"))
            elif not _number_appears(evidence, value):
                out.append(issue("numeric_grounding", "signing", "error", path,
                                 f"{label} {value} 未在关联故事原始证据或标题中出现，疑似臆造数字"))
    return out


def _check_metrics_match_arrays(edition: dict, context: dict) -> list[dict]:
    expected = compute_metrics(edition, context.get("taxonomy"))
    metrics = edition.get("summary", {}).get("metrics") if isinstance(edition.get("summary"), dict) else None
    if not isinstance(metrics, dict):
        return [issue("metrics_match_arrays", "edition", "error", "summary.metrics", "缺少 metrics 对象")]
    out: list[dict] = []
    for key, want in expected.items():
        got = metrics.get(key)
        if got != want:
            out.append(issue("metrics_match_arrays", "edition", "error", f"summary.metrics.{key}",
                             f"指标值 {got!r} 与实际数组计算结果 {want!r} 不一致"))
    return out


# ---------------------------------------------------------------- 规则表
@dataclass(frozen=True)
class Rule:
    id: str
    scope: str
    severity: str
    check: Callable[[dict, dict], list[dict]]

    def __post_init__(self) -> None:
        if self.severity not in ("error", "warning", "info"):
            raise ValueError(f"未知 severity：{self.severity!r}")


RULES: tuple[Rule, ...] = (
    Rule("schema_required", "edition", "error", _check_schema),
    Rule("unique_story_ids", "edition", "error", _check_unique_ids),
    Rule("valid_coordinates", "edition", "error", _check_coordinates),
    Rule("story_has_source", "story", "error", _check_story_sources),
    Rule("signing_story_link", "signing", "error", _check_signing_story_link),
    Rule("insight_anchors_valid", "insight", "error", _check_insight_anchors),
    Rule("six_operating_factors", "edition", "error", _check_six_operating_factors),
    Rule("no_banlist_wording", "text", "error", _check_no_banlist),
    Rule("numeric_grounding", "signing", "error", _check_numeric_grounding),
    Rule("metrics_match_arrays", "edition", "error", _check_metrics_match_arrays),
)


def run_rules(edition: dict, raw_evidence_pool: list[dict] | None = None, taxonomy: dict | None = None) -> list[dict]:
    """按注册顺序执行全部规则。"""
    context = {"raw_evidence_pool": raw_evidence_pool, "taxonomy": taxonomy}
    out: list[dict] = []
    for rule in RULES:
        out.extend(rule.check(edition, context))
    return out
