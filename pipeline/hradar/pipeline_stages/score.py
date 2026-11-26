"""盲评打分：隐去来源身份后由 LLM 按四轴打分，失败时退回确定性规则。"""

from __future__ import annotations

import json
import re
import sys
from datetime import date
from typing import Any, Mapping

from .. import TaxonomyView
from ..llm import LLMError, text_hash

CATEGORIES = ("signing", "competitor", "operating", "outbound", "market_data")
CATEGORY_LABELS = {
    "signing": "签约与开业", "competitor": "竞品大事件", "operating": "经营要素",
    "outbound": "中国酒管出海", "market_data": "行业与业绩数据",
}
DEAL_WORDS = (
    "sign", "signed", "signing", "opens", "opening", "open", "launch", "acquire", "acquisition",
    "joint venture", "jv", "franchise", "management agreement", "conversion", "rebrand",
    "development", "pipeline", "签约", "开业", "收购", "合资", "加盟", "翻牌", "管理合同", "落地",
)
OPERATING_WORDS = (
    "revpar", "adr", "occupancy", "arrivals", "visitor", "tourist", "visa", "flight", "airlift",
    "airline", "fuel", "jet", "interest rate", "inflation", "labor", "wage", "ota", "booking",
    "入住率", "房价", "客流", "签证", "航线", "运力", "油价", "汇率", "利率", "用工", "工资", "渠道",
    "免签", "游客",
)
DATA_WORDS = (
    "report", "forecast", "outlook", "index", "survey", "results", "数据", "报告", "预测",
    "指数", "季报", "财报", "统计",
)
CHINA_WORDS = (
    "锦江", "华住", "首旅", "格林", "东呈", "尚美", "亚朵", "德胧", "君亭", "开元", "旅悦",
    "中旅", "复星", "中国", "china", "chinese", "jinjiang", "huazhu", "btg", "dossen", "atour",
    "greentree", "出海",
)
FACTOR_RULES = (
    ("visa_demand", ("visa", "arrival", "tourist", "visitor", "免签", "签证", "客流", "游客", "入境")),
    ("aviation", ("airline", "flight", "airlift", "route", "airport", "航班", "航线", "运力", "机场")),
    ("revpar_pricing", ("revpar", "adr", "occupancy", "rate", "pricing", "房价", "入住率", "价格")),
    ("cost_fx", ("currency", "exchange", "interest rate", "inflation", "fuel", "oil", "汇率", "利率",
                 "油价", "通胀", "造价", "成本")),
    ("policy_labor", ("policy", "tax", "visa fee", "labor", "wage", "strike", "政策", "税", "用工",
                      "工资", "罢工", "监管")),
    ("channel_tech", ("ota", "booking", "channel", "direct booking", "loyalty", "渠道", "直订",
                      "会员", "数智", "系统")),
)


def _log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def _clamp(value: Any, low: float = 0.0, high: float = 100.0) -> float:
    try:
        num = float(value)
    except (TypeError, ValueError):
        return low
    return max(low, min(high, num))


def _load_prompt(prompt: str | None, prompt_hash: str | None, name: str = "score") -> tuple[str, str]:
    if prompt:
        return prompt, prompt_hash or text_hash(prompt)
    from ..industry import load_prompt

    text, hashed = load_prompt(name)
    return text, prompt_hash or hashed


def _blind_candidates(clusters: list[dict]) -> list[dict]:
    """盲评输入：不带 source_name / source_id，只保留可判断质量的中性统计。"""
    out = []
    for cluster in clusters:
        out.append({
            "id": cluster["cluster_id"],
            "title": cluster["title"][:240],
            "summary": cluster["summary"][:500],
            "published_date": (cluster.get("published_at") or "")[:10],
            "coverage": {
                "reports": len(cluster["items"]),
                "independent_sites": cluster["source_count"],
                "tier_mix": sorted(cluster.get("tier_counts") or {}),
            },
            "entities": {
                "groups": cluster.get("groups") or [],
                "brands": cluster.get("brands") or [],
                "country_iso": cluster.get("country_iso"),
                "city": cluster.get("city"),
            },
            "is_roundup": bool(cluster.get("is_roundup")),
        })
    return out


def _render(prompt: str, clusters: list[dict]) -> str:
    return (
        f"{prompt}\n\n<candidates>\n{json.dumps(_blind_candidates(clusters), ensure_ascii=False)}\n"
        "</candidates>\n\n"
        "请只输出一个 JSON 对象：\n"
        '{"scores": [{"id": "c01", "sea_relevance": 0-100, "business_substance": 0-100, '
        '"operating_impact": 0-100, "source_reliability": 0-100, "heat": 0-100, '
        '"category": "signing|competitor|operating|outbound|market_data", '
        '"factor": "visa_demand|aviation|revpar_pricing|cost_fx|policy_labor|channel_tech|null"}]}\n'
        "每个候选都要给出分数；category 与 factor 必须来自给定枚举。"
    )


def _parse_scores(data: Mapping) -> dict[str, dict]:
    rows = data.get("scores") or data.get("items") or data.get("results") or []
    if isinstance(rows, Mapping):
        rows = [dict(value, id=key) for key, value in rows.items() if isinstance(value, Mapping)]
    out: dict[str, dict] = {}
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, Mapping):
            continue
        cid = str(row.get("id") or row.get("cluster_id") or row.get("candidate_id") or "")
        if cid:
            out[cid] = dict(row)
    return out


def _text(cluster: dict) -> str:
    return f"{cluster.get('title') or ''} {cluster.get('summary') or ''}".lower()


def has_word(body: str, word: str) -> bool:
    """中文按子串；英文按词边界（允许复数 s），避免 sign→significantly 这类误判。"""
    if not word:
        return False
    if word.isascii():
        return re.search(rf"(?<![0-9a-z]){re.escape(word)}s?(?![0-9a-z])", body) is not None
    return word in body


def infer_factor(text: str) -> str | None:
    body = (text or "").lower()
    for key, words in FACTOR_RULES:
        if any(has_word(body, word) for word in words):
            return key
    return None


def infer_category(cluster: dict, view: TaxonomyView | None = None) -> str:
    body = _text(cluster)
    camp = None
    if view:
        entry = view.group(cluster.get("primary_group"))
        camp = entry.get("camp") if entry else None
    if (camp == "china" or any(has_word(body, word) for word in CHINA_WORDS)) and any(
        has_word(body, word) for word in DEAL_WORDS
    ):
        return "outbound"
    if any(has_word(body, word) for word in DEAL_WORDS):
        return "signing"
    if any(has_word(body, word) for word in OPERATING_WORDS) or infer_factor(body):
        return "operating"
    if any(has_word(body, word) for word in DATA_WORDS):
        return "market_data"
    return "competitor"


def _recency_score(published: Any, edition_date: str | None) -> float:
    from .. import parse_ts

    ts = parse_ts(published)
    if not ts or not edition_date:
        return 40.0
    try:
        days = (date.fromisoformat(edition_date) - ts.date()).days
    except ValueError:
        return 40.0
    return 100.0 if days <= 1 else 70.0 if days <= 2 else 40.0 if days <= 3 else 15.0


def heuristic_scores(clusters: list[dict], *, taxonomy: Any = None,
                     edition_date: str | None = None) -> dict[str, dict]:
    """确定性规则打分：无 LLM 或 LLM 不可用时的兜底，保证每日版次永远出得来。"""
    view = taxonomy if isinstance(taxonomy, TaxonomyView) else TaxonomyView(taxonomy)
    rows: dict[str, dict] = {}
    for cluster in clusters:
        body = _text(cluster)
        country = cluster.get("country_iso")
        sea_hits = sum(1 for c in view.countries if c["sea"] and (c["zh"].lower() in body or (c["en"] and c["en"].lower() in body)))
        if view.is_sea(country):
            sea = 92.0
        elif sea_hits:
            sea = 72.0
        elif country:
            sea = 25.0
        else:
            sea = 35.0
        deal_hits = sum(1 for word in DEAL_WORDS if has_word(body, word))
        operating_hits = sum(1 for word in OPERATING_WORDS if has_word(body, word))
        rooms_bonus = 12.0 if any(has_word(body, token) for token in ("间客房", "rooms", "keys", "签约", "signing")) else 0.0
        multi = min(3, cluster["source_count"])
        substance = 30 + min(35, deal_hits * 9) + 10 * multi + rooms_bonus
        factor = infer_factor(body)
        impact = 28 + min(32, operating_hits * 8) + (18 if factor else 0) + (8 if deal_hits else 0)
        tiers = cluster.get("tier_counts") or {}
        reliability = 92.0 if tiers.get("T1") else 70.0 if tiers.get("T2") else 48.0
        reliability += min(8.0, 3.0 * cluster["source_count"])
        coverage = min(100.0, 25.0 * cluster["source_count"])
        freshness = _recency_score(cluster.get("published_at"), edition_date)
        importance = 0.35 * sea + 0.30 * _clamp(substance) + 0.20 * _clamp(impact) + 0.15 * _clamp(reliability)
        heat = 0.55 * importance + 0.30 * coverage + 0.15 * freshness
        if cluster.get("is_roundup"):
            importance *= 0.7
            heat *= 0.75
        category = infer_category(cluster, view)
        if cluster.get("is_roundup"):
            category = "market_data"
        rows[cluster["cluster_id"]] = {
            "sea_relevance": round(_clamp(sea), 1),
            "business_substance": round(_clamp(substance), 1),
            "operating_impact": round(_clamp(impact), 1),
            "source_reliability": round(_clamp(reliability), 1),
            "heat": round(_clamp(heat), 1),
            "category": category,
            "factor": factor if category == "operating" else None,
            "importance": round(_clamp(importance), 1),
        }
    return rows


def _merge_row(cluster: dict, row: Mapping, view: TaxonomyView, edition_date: str | None = None) -> dict:
    axes = {
        "sea_relevance": _clamp(row.get("sea_relevance"), 0, 100),
        "business_substance": _clamp(row.get("business_substance"), 0, 100),
        "operating_impact": _clamp(row.get("operating_impact"), 0, 100),
        "source_reliability": _clamp(row.get("source_reliability"), 0, 100),
    }
    importance = 0.35 * axes["sea_relevance"] + 0.30 * axes["business_substance"] + 0.20 * axes["operating_impact"] + 0.15 * axes["source_reliability"]
    category = str(row.get("category") or "").strip().lower()
    if category not in CATEGORIES:
        category = infer_category(cluster, view)
    factor = str(row.get("factor") or "").strip().lower() or None
    if category != "operating":
        factor = None
    elif factor not in {key for key, _ in FACTOR_RULES}:
        factor = infer_factor(_text(cluster))
    coverage = min(100.0, 25.0 * cluster["source_count"])
    freshness = _recency_score(cluster.get("published_at"), edition_date)
    heat = _clamp(row.get("heat")) if row.get("heat") is not None else 0.55 * importance + 0.30 * coverage + 0.15 * freshness
    if cluster.get("is_roundup"):
        importance *= 0.7
        heat *= 0.8
        category, factor = "market_data", None
    return {
        "axes": {key: round(value, 1) for key, value in axes.items()},
        "importance": round(_clamp(importance), 1),
        "heat": round(_clamp(heat), 1),
        "category": category,
        "factor": factor,
    }


def score_clusters(clusters: list[dict], *, llm: Any = None, taxonomy: Any = None,
                   prompt: str | None = None, prompt_hash: str | None = None,
                   edition_date: str | None = None, min_stories: int = 14,
                   max_stories: int = 20, deep_min: int = 6,
                   deep_max: int = 8) -> list[dict]:
    """盲评 + 混合打分，返回按重要性排序的候选故事（含 is_deep 标记）。"""
    view = taxonomy if isinstance(taxonomy, TaxonomyView) else TaxonomyView(taxonomy)
    if not clusters:
        return []
    prompt_text, version = _load_prompt(prompt, prompt_hash) if prompt else ("", "")
    llm_rows: dict[str, dict] = {}
    if llm is not None and not getattr(llm, "offline", False):
        if not prompt_text:
            try:
                prompt_text, version = _load_prompt(None, None)
            except (FileNotFoundError, ValueError) as exc:
                _log(f"  [score] 提示词不可用，改用规则打分：{exc}")
        if prompt_text:
            try:
                data = llm.chat_json(
                    prompt_text, _render(prompt_text, clusters), tag="score", prompt_version=version,
                    fallback=lambda: {"scores": []},
                )
                llm_rows = _parse_scores(data)
            except LLMError as exc:
                _log(f"  [score] LLM 打分失败，改用规则打分：{exc}")
    heuristic = heuristic_scores(clusters, taxonomy=view, edition_date=edition_date)
    scored = []
    for cluster in clusters:
        cid = cluster["cluster_id"]
        row = llm_rows.get(cid)
        if row:
            merged_row = dict(heuristic.get(cid) or {})
            merged_row.update({key: value for key, value in row.items() if value is not None})
            merged = _merge_row(cluster, merged_row, view, edition_date)
            merged["scores_source"] = "llm"
        else:
            base = heuristic.get(cid) or _merge_row(cluster, {}, view, edition_date)
            merged = {
                "axes": {k: base[k] for k in ("sea_relevance", "business_substance", "operating_impact", "source_reliability")},
                "importance": base["importance"], "heat": base["heat"],
                "category": base["category"], "factor": base["factor"], "scores_source": "heuristic",
            }
        story = dict(cluster)
        story.update(merged)
        story["sea_relevance"] = merged["axes"]["sea_relevance"]
        scored.append(story)
    scored.sort(key=lambda s: (s["importance"], s["heat"]), reverse=True)
    target = max_stories if len(scored) > max_stories else len(scored)
    target = min(max(target, int(min_stories)), len(scored))
    scored = scored[:target]
    deep_n = min(len(scored), max(int(deep_min), min(int(deep_max), round(len(scored) * 0.4))))
    for rank, story in enumerate(scored):
        story["is_deep"] = rank < deep_n
        story["category_label"] = CATEGORY_LABELS.get(story["category"], "竞品大事件")
    return scored
