"""每日合成：LLM 出导语/经营因子/出海启示；计数、地图走廊与国家统计全部由 Python 算。"""

from __future__ import annotations

import json
import sys
from collections import Counter
from typing import Any, Mapping

from .. import TaxonomyView
from ..llm import LLMError, text_hash

FACTORS = (
    ("visa_demand", "客流与签证"),
    ("aviation", "航空运力"),
    ("revpar_pricing", "RevPAR与房价"),
    ("cost_fx", "利率汇率与造价"),
    ("policy_labor", "政策税费与用工"),
    ("channel_tech", "OTA渠道与数智化"),
)
FACTOR_KEYS = {key for key, _ in FACTORS}
SIGNAL_LABELS = {"positive": "偏利好", "negative": "偏利空", "mixed": "多空交织", "neutral": "中性"}


def _log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def _load_prompt(prompt: str | None, prompt_hash: str | None, name: str = "synthesize") -> tuple[str, str]:
    if prompt:
        return prompt, prompt_hash or text_hash(prompt)
    from ..industry import load_prompt

    text, hashed = load_prompt(name)
    return text, prompt_hash or hashed


def _clip(text: str, limit: int = 36) -> str:
    body = (text or "").strip()
    return body if len(body) <= limit else body[: limit - 1].rstrip("，,。 ") + "…"


def _health_numbers(health: Any) -> dict:
    data = health if isinstance(health, Mapping) else {}
    ok_list = data.get("ok_sources") or data.get("sources_ok")
    ok = len(ok_list) if isinstance(ok_list, (list, tuple, set)) else int(data.get("ok") or 0)
    failed = int(data.get("failed") or 0)
    total = int(data.get("total") or data.get("sources_total") or data.get("total_sources") or ok + failed)
    items = int(data.get("items_fetched") or data.get("items") or 0)
    comparable = data.get("comparable_sources")
    return {
        "ok": ok, "failed": failed, "total": total, "items_fetched": items,
        "comparable_sources": int(comparable if isinstance(comparable, (int, float)) else ok),
    }


def _metrics(stories: list[dict], signings: list[dict], health: dict, view: TaxonomyView) -> dict:
    sea_count = sum(
        1 for story in stories
        if view.is_sea(story.get("country_iso")) or float(story.get("sea_relevance") or 0) >= 70
    )
    operating = sum(1 for story in stories if story.get("category") == "operating" or story.get("factor"))
    return {
        "stories_count": len(stories),
        "sea_stories_count": sea_count,
        "new_signings_count": len(signings),
        "operating_signals_count": operating,
        "sources_ok": health["ok"],
        "sources_total": health["total"],
    }


def _compact(stories: list[dict]) -> list[dict]:
    return [
        {
            "id": story["id"], "title": story["title"], "summary": (story.get("summary") or "")[:240],
            "category": story.get("category"), "country_iso": story.get("country_iso"),
            "city": story.get("city"), "importance": story.get("importance"),
            "factor": story.get("factor"),
        }
        for story in stories
    ]


def _parse_factors(data: Mapping) -> tuple[str, dict[str, dict]]:
    overview = str(data.get("factors_overview") or data.get("operating_overview") or "").strip()
    raw = data.get("factors") or data.get("operating_factors") or {}
    rows: dict[str, dict] = {}
    if isinstance(raw, Mapping):
        for key, value in raw.items():
            if isinstance(value, Mapping):
                rows[str(key)] = dict(value)
            elif isinstance(value, str):
                rows[str(key)] = {"summary": value}
    elif isinstance(raw, list):
        for value in raw:
            if isinstance(value, Mapping) and value.get("key"):
                rows[str(value["key"])] = dict(value)
    return overview, rows


def _factors(rows: dict[str, dict], overview: str, stories: list[dict]) -> dict:
    valid_ids = {story["id"] for story in stories}
    by_factor: dict[str, list[str]] = {}
    for story in stories:
        if story.get("factor"):
            by_factor.setdefault(story["factor"], []).append(story["id"])
    result = []
    for key, label in FACTORS:
        row = rows.get(key) or {}
        signal = str(row.get("signal") or "neutral").lower()
        if signal not in SIGNAL_LABELS:
            signal = "neutral"
        anchors = [sid for sid in row.get("story_ids") or [] if sid in valid_ids][:4]
        anchors = anchors or by_factor.get(key, [])[:3]
        summary = (row.get("summary") or "").strip()
        if not summary:
            summary = "今日公开信息未出现足以改变判断的新信号。" if not anchors else f"今日有 {len(anchors)} 条相关动态，方向尚待更多数据确认。"
        result.append({
            "key": key, "label": label, "signal": signal, "signal_label": SIGNAL_LABELS[signal],
            "summary": summary, "story_ids": anchors,
        })
    if not overview:
        active = sum(1 for row in result if row["signal"] != "neutral")
        overview = (
            f"今日 {len(result)} 项经营因子中 {active} 项出现方向性变化，整体以客流与成本两端最值得跟踪。"
            if active else "今日经营要素整体平稳，未出现足以改变区域判断的新变量。"
        )
    return {"overview": overview, "factors": result}


def _fallback_summary(stories: list[dict], signings: list[dict], metrics: dict, view: TaxonomyView) -> tuple[str, str]:
    headline = _clip(stories[0]["title"]) if stories else "今日东南亚酒店市场暂无重大公开动态"
    countries = Counter(s.get("country_iso") for s in stories if s.get("country_iso"))
    names = [view.country_zh(iso) or iso for iso, _ in countries.most_common(3)]
    overview = (
        f"今日监测到 {metrics['stories_count']} 条要点，其中东南亚相关 {metrics['sea_stories_count']} 条，"
        f"新增签约与开业 {metrics['new_signings_count']} 起。"
    )
    if names:
        overview += f"动态最集中在{'、'.join(names)}。"
    if signings:
        overview += "轻资产签约与品牌翻牌仍是主要扩张方式。"
    return headline, overview


def _fallback_insights(stories: list[dict], signings: list[dict], metrics: dict, view: TaxonomyView) -> list[dict]:
    countries = Counter(s.get("country_iso") for s in stories if s.get("country_iso"))
    names = [view.country_zh(iso) or iso for iso, _ in countries.most_common(2)]
    place = "、".join(names) if names else "东南亚核心市场"
    anchors = [s["id"] for s in stories[:3]]
    sign_anchors = [s["id"] for s in stories if s.get("category") in ("signing", "outbound")][:3] or anchors
    return [
        {
            "title": f"{place}仍是当前增量最集中的方向",
            "thesis": f"今日 {metrics['sea_stories_count']} 条东南亚相关动态显示，签约与开业节奏集中在核心旅游城市，"
                      "头部集团更倾向用多品牌组合覆盖不同客群。",
            "action_for_china": "优先绑定本地头部开发商与存量资产，用中高端品牌打包进入，避免单店竞标抬高成本。",
            "risk_watch": "核心地段租金与人力成本仍在抬升，需在投资测算中预留翻牌改造与用工上涨空间。",
            "anchored_story_ids": anchors,
            "countries": [iso for iso, _ in countries.most_common(3)],
        },
        {
            "title": "轻资产与品牌翻牌仍是进入东南亚的主路径",
            "thesis": f"今日共记录 {metrics['new_signings_count']} 起签约类事件，委托管理与特许加盟占比不低，"
                      "说明业主更看重品牌导流与运营能力而非重资产投入。",
            "action_for_china": "把会员体系与分销能力做成可量化的招商材料，用小规模管理合同先落地再扩品牌矩阵。",
            "risk_watch": "本地业主对管理费与业绩承诺敏感，合同条款需留出市场波动缓冲。",
            "anchored_story_ids": sign_anchors,
            "countries": [iso for iso, _ in countries.most_common(3)],
        },
    ]


def _insights(raw: Any, stories: list[dict], fallback: list[dict], view: TaxonomyView) -> list[dict]:
    if not stories:
        return []
    valid = {story["id"]: story for story in stories}
    result = []
    for row in raw if isinstance(raw, list) else []:
        if not isinstance(row, Mapping):
            continue
        anchors = [sid for sid in row.get("anchored_story_ids") or [] if sid in valid][:4]
        if not anchors:
            anchors = [story["id"] for story in stories[:2]]
        countries = sorted({valid[sid].get("country_iso") for sid in anchors if valid[sid].get("country_iso")})
        title = (row.get("title") or "").strip()
        thesis = (row.get("thesis") or "").strip()
        if not title or not thesis:
            continue
        result.append({
            "title": title, "thesis": thesis,
            "action_for_china": (row.get("action_for_china") or "").strip() or fallback[0]["action_for_china"],
            "risk_watch": (row.get("risk_watch") or "").strip() or fallback[0]["risk_watch"],
            "anchored_story_ids": anchors, "countries": countries,
        })
    for extra in fallback:
        if len(result) >= 2:
            break
        if all(entry["title"] != extra["title"] for entry in result):
            result.append(extra)
    result = result[:3]
    for index, entry in enumerate(result, start=1):
        entry["id"] = f"ins-{index:02d}"
        if not entry["countries"]:
            entry["countries"] = [valid[sid].get("country_iso") for sid in entry["anchored_story_ids"] if valid[sid].get("country_iso")][:3]
    return result


def _corridors(stories: list[dict], view: TaxonomyView, limit: int = 8) -> list[dict]:
    corridors = []
    for story in sorted(stories, key=lambda s: float(s.get("importance") or 0), reverse=True):
        if story.get("is_roundup"):
            continue
        origin, dest = story.get("origin_iso"), story.get("country_iso")
        if not origin or not dest or origin == dest:
            continue
        if story.get("category") not in ("outbound", "signing", "competitor", "market_data"):
            continue
        from_lat, from_lng = story.get("origin_lat"), story.get("origin_lng")
        if not isinstance(from_lat, (int, float)) or not isinstance(from_lng, (int, float)):
            continue
        group_name = (story.get("group_names") or [None])[0] or "国际酒店集团"
        camp = None
        if story.get("groups"):
            entry = view.group(story["groups"][0])
            camp = entry.get("camp") if entry else None
        corridors.append({
            "id": f"cor-{len(corridors) + 1:02d}",
            "from_label": f"{view.country_zh(origin) or origin}·{story.get('origin_city') or '总部'}",
            "from_lat": float(from_lat), "from_lng": float(from_lng),
            "to_label": f"{story.get('country_zh') or dest}·{story.get('city') or '多地'}",
            "to_iso": dest, "to_lat": float(story.get("lat") or 0), "to_lng": float(story.get("lng") or 0),
            "group_camp": camp or "global",
            "label": f"{group_name}{'出海' if camp == 'china' else '布局'}",
            "story_id": story["id"],
        })
        if len(corridors) >= limit:
            break
    return corridors


def _country_stats(stories: list[dict], signings: list[dict]) -> dict:
    stats: dict[str, dict] = {}
    sign_counts = Counter(s.get("country_iso") for s in signings if s.get("country_iso"))
    for story in stories:
        iso = story.get("country_iso")
        if not iso or story.get("is_roundup"):
            continue
        entry = stats.setdefault(iso, {"stories": 0, "signings": 0, "heat": 0})
        entry["stories"] += 1
        entry["signings"] = int(sign_counts.get(iso, 0))
        entry["heat"] = max(entry["heat"], int(float(story.get("heat") or 0)))
    for iso, count in sign_counts.items():
        if iso and iso not in stats:
            stats[iso] = {"stories": 0, "signings": int(count), "heat": 0}
    return stats


def synthesize_edition(stories: list[dict], signings: list[dict], *, llm: Any = None, taxonomy: Any = None,
                        edition_date: str, generated_at: str | None = None, source_health: Any = None,
                        window_hours: int = 48, macro: dict | None = None, prompt: str | None = None,
                        prompt_hash: str | None = None) -> dict:
    """合成完整版次；所有计数、走廊与国家统计都在 Python 侧确定性计算。"""
    from .. import config
    from ..destinations import build_destinations

    view = taxonomy if isinstance(taxonomy, TaxonomyView) else TaxonomyView(taxonomy)
    health = _health_numbers(source_health)
    metrics = _metrics(stories, signings, health, view)
    fallback_headline, fallback_overview = _fallback_summary(stories, signings, metrics, view)
    fallback_ins = _fallback_insights(stories, signings, metrics, view)
    data: dict = {}
    prompt_text, version = "", ""
    if prompt:
        prompt_text, version = _load_prompt(prompt, prompt_hash)
    elif llm is not None and not getattr(llm, "offline", False) and stories:
        try:
            prompt_text, version = _load_prompt(None, None)
        except (FileNotFoundError, ValueError) as exc:
            _log(f"  [synthesize] 提示词不可用，使用确定性合成：{exc}")
    if llm is not None and not getattr(llm, "offline", False) and stories and prompt_text:
        user = (
            f"{prompt_text}\n\n<stories>\n{json.dumps(_compact(stories), ensure_ascii=False)}\n</stories>\n\n"
            "请只输出一个 JSON 对象：\n"
            '{"headline": "<=36字中文总览", "overview": "2-3句编辑部导语", '
            '"factors_overview": "经营要素综述一句", '
            '"factors": [{"key": "visa_demand", "signal": "positive|negative|mixed|neutral", '
            '"summary": "基于今日新闻的归纳", "story_ids": ["st-..."]}], '
            '"outbound_insights": [{"title": "判断", "thesis": "2-3句论证", '
            '"action_for_china": "可执行建议", "risk_watch": "风险", '
            '"anchored_story_ids": ["st-..."]}]}\n'
            "factors 必须覆盖全部 6 个固定 key（visa_demand、aviation、revpar_pricing、cost_fx、"
            "policy_labor、channel_tech）；outbound_insights 给 2-3 条；不要计算任何数量。"
        )
        try:
            data = llm.chat_json(prompt_text, user, tag="synthesize", prompt_version=version,
                                 fallback=lambda: {})
        except LLMError as exc:
            _log(f"  [synthesize] LLM 合成失败，使用确定性兜底：{exc}")
    headline = _clip((data.get("headline") or "").strip() or fallback_headline)
    overview = (data.get("overview") or "").strip() or fallback_overview
    factors_overview, factor_rows = _parse_factors(data)
    operating = _factors(factor_rows, factors_overview, stories)
    insights = _insights(data.get("outbound_insights"), stories, fallback_ins, view)
    edition = {
        "schema_version": 1,
        "edition": edition_date,
        "generated_at": generated_at or config.utc_now_iso(),
        "window_hours": int(window_hours),
        "summary": {"headline": headline, "overview": overview, "metrics": metrics},
        "stories": stories,
        "signings_today": signings,
        "operating_factors": {"overview": operating["overview"], "factors": operating["factors"],
                              "macro": macro or {}},
        "outbound_insights": insights,
        "destinations": build_destinations(stories, signings, macro),
        "map_highlights": {"corridors": _corridors(stories, view), "country_stats": _country_stats(stories, signings)},
        "source_health": health,
    }
    for story in edition["stories"]:  # 内部聚类标记不进入对外契约
        story.pop("is_roundup", None)
    return edition
