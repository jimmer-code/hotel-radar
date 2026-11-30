"""中文写作：批量调用 write.md，产出契约故事卡并结构化抽取当日签约。"""

from __future__ import annotations

import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Mapping

from .. import TaxonomyView, clean_text, iso_utc, parse_ts
from ..destinations import city_coords, resolve_iata_code
from ..llm import LLMError, text_hash
from ..signings import is_placeholder, ledger_rejection, same_event
from .evidence import clean_fact_list, evidence_level, evidence_text, strip_unsupported_undisclosed
from .score import CATEGORIES, CATEGORY_LABELS, has_word

TIER_LABELS = {"luxury": "奢华", "upper_upscale": "高端", "upscale": "中高端", "midscale": "中端",
               "economy": "经济型", "lifestyle": "生活方式", "serviced_apt": "服务式公寓"}
TIERS = tuple(TIER_LABELS)
ACTION_LABELS = {"signing": "新签约", "opening": "新开业", "conversion": "翻牌转换", "jv": "合资合作", "acquisition": "收购"}
DEAL_MODEL_LABELS = {"new_build": "新建开发", "conversion": "翻牌改造", "franchise": "特许加盟",
                     "management": "委托管理", "jv": "合资公司", "partnership": "多品牌战略合作", "undisclosed": "模式待核实"}
# 底库别名索引跳过 3 字符短码（lhg/rhg/ghg）且未收录部分旧称，这里按母集团兜底，避免阵营误判。
GROUP_HINTS = {"louvre": "jinjiang", "carlson rezidor": "jinjiang", "radisson hospitality": "jinjiang",
               "park inn": "jinjiang", "park plaza": "jinjiang", "country inn": "jinjiang",
               "lhg": "jinjiang", "rhg": "jinjiang", "ghg": "greentree",
               "丽柏": "jinjiang", "丽怡": "jinjiang"}
_log = lambda msg: print(msg, file=sys.stderr, flush=True)  # noqa: E731
ROOMS_RE = re.compile(r"([\d][\d,]{1,6})\s*(?:间客房|间房|客房|rooms?|keys?)")
ROOMS_LOOSE_RE = re.compile(r"([\d][\d,]{1,6})\s*间(?!餐|会议|宴会|商铺|车位|健身|办公)")
PROPS_RE = re.compile(r"(\d{1,3})\s*(?:家酒店|家(?![餐酒咖商零门])|处物业|properties|hotels|projects)")
OPEN_RANGE_RE = re.compile(r"(20\d{2})\s*[-–—~至到]\s*(20\d{2})")
OPEN_CUE_RE = re.compile(r"(20\d{2})\s*年(?:\s*(\d{1,2})\s*月)?\s*(?:开业|揭幕|迎客|投入运营)")
OPEN_HINT_RE = re.compile(
    r"(?:预计|计划|拟于|将于|定于|expected|slated|opening|opens)\D{0,12}?(20\d{2})(?:\s*年?\s*(\d{1,2})\s*月)?"
)
PARTNER_RE = re.compile(
    r"(?:与|同|联合|联手)\s*([^\s，。；、在将于拟就]{2,24}?)\s*(?:签署|签订|达成|合资|共建|合作|收购)"
    r"|(?:partners? with|partnership with|joint venture with|signs? with|signed with)\s+"
    r"([A-Z][A-Za-z0-9&.\-]*(?:\s+[A-Z][A-Za-z0-9&.\-]*){0,4}?)(?=\s+(?:to|for|on|in|at)\b|[,.;)]|$)"
)
PARTNER_STOP = {"业主", "本地业主", "当地业主", "开发商", "当地开发商", "合作伙伴", "合作方", "投资方"}
DEAL_WORDS = ("sign", "signed", "signing", "opens", "opening", "acquire", "acquisition", "joint venture",
              "jv", "franchise", "management agreement", "conversion", "rebrand", "签约", "开业", "收购",
              "合资", "加盟", "翻牌", "管理合同")


def _load_prompt(prompt: str | None, prompt_hash: str | None, name: str = "write") -> tuple[str, str]:
    if not prompt:
        from ..industry import load_prompt

        prompt, hashed = load_prompt(name)
        prompt_hash = prompt_hash or hashed
    return prompt, prompt_hash or text_hash(prompt)


def _render(prompt: str, batch: list[dict]) -> str:
    lines = [prompt, "", "<candidates>"]
    for cluster in batch:
        lines.extend([f'  <candidate id="{cluster["cluster_id"]}">', f"    title: {cluster['title']}"])
        if cluster.get("summary"):
            lines.append(f"    summary: {cluster['summary'][:600]}")
        lines.append(f"    category_hint: {cluster.get('category')}")
        entities = {"groups": cluster.get("groups") or [], "brands": cluster.get("brands") or [],
                    "country_iso": cluster.get("country_iso"), "city": cluster.get("city")}
        lines.append(f"    entities: {json.dumps(entities, ensure_ascii=False)}")
        lines.append("    <source_evidence>")
        for item in cluster["items"][:6]:
            lines.append(f"      - [{item['published_at']}] {item['source_name']} ({item['tier']}): {item['title']}")
            if item["summary"]:
                lines.append(f"        {item['summary'][:420]}")
        lines.extend(["    </source_evidence>", "  </candidate>"])
    lines.extend([
        "</candidates>", "", "请只输出一个 JSON 对象：",
        '{"stories": [{"id": "c01", "title": "简体中文标题", "summary": "2-4句事实摘要", "key_facts": ["事实1", "事实2"], '
        '"outbound_angle": "对锦江东南亚的启示", "category": "signing|competitor|operating|outbound|market_data", '
        '"factor": "visa_demand|aviation|revpar_pricing|cost_fx|policy_labor|channel_tech|null", '
        '"tier": "luxury|upper_upscale|upscale|midscale|economy|lifestyle|serviced_apt", "groups": ["hotel-group-id"], '
        '"brands": ["Brand Name"], "country_iso": "THA", "city": "曼谷", "origin_iso": "USA", "origin_city": "美国总部", '
        '"deep_analysis": {"read_minutes": 5, "lede": "一句话定调", "deal_structure": "2段共240-360字商业与交易结构拆解（段间用\\n\\n分隔）", '
        '"competitive_impact": "2段共220-320字三阵营竞品格局冲击", "china_playbook": "2-3段共240-360字锦江东南亚可执行打法", '
        '"risk_redlines": "2段共180-260字合规与财务风险红线", '
        '"evidence_points": [{"claim": "可溯源事实", "source_name": "媒体名", "tier": "T1"}]}}], '
        '"signings": [{"candidate_id": "c01", "action": "signing|opening|conversion|jv|acquisition", '
        '"deal_model": "new_build|conversion|franchise|management|jv|partnership|undisclosed", "rooms": 2360, '
        '"properties_count": 4, "expected_open": "2027-2029", "partner": "合作方名称", "brand": "品牌组合", '
        '"summary": "一句话项目要点"}]}',
        "所有标题与摘要必须是简体中文；数字、主体、国别只能来自 source_evidence，禁止补充外部知识。",
    ])
    return "\n".join(lines)


def _parse(data: Mapping) -> tuple[dict[str, dict], dict[str, dict]]:
    stories: dict[str, dict] = {}
    signings: dict[str, dict] = {}
    for key, id_keys, bucket in (("stories", ("id", "candidate_id", "cluster_id"), stories),
                                 ("signings", ("candidate_id", "story_id", "id"), signings)):
        for row in data.get(key) or []:
            cid = str(next((row.get(name) for name in id_keys if row.get(name)), "")) if isinstance(row, Mapping) else ""
            if cid:
                bucket[cid] = dict(row)
    return stories, signings


def _coords(row: Mapping, cluster: dict, view: TaxonomyView, taxonomy: Any, country_iso: str | None,
            city: str | None) -> tuple[float, float]:
    lat, lng = row.get("lat"), row.get("lng")
    if isinstance(lat, (int, float)) and isinstance(lng, (int, float)):
        return float(lat), float(lng)
    local = city_coords(city)
    if local:
        return local
    if country_iso and city:
        from ..industry import resolve_city_coords

        resolved = resolve_city_coords(country_iso, city, taxonomy)
        if resolved and resolved[0] is not None:
            return float(resolved[0]), float(resolved[1])
    if cluster.get("lat") is not None and cluster.get("lng") is not None:
        return float(cluster["lat"]), float(cluster["lng"])
    clat, clng = view.country_coords(country_iso)
    if clat is not None and clng is not None:
        return float(clat), float(clng)
    return 0.0, 0.0


def _as_list(value: Any) -> list:
    return list(value) if isinstance(value, (list, tuple)) else ([value] if value else [])


def _group_ids(values: Any, cluster: dict, view: TaxonomyView, extra_brands: Any = None) -> list[str]:
    ids: list[str] = []
    for value in _as_list(values) or _as_list(cluster.get("groups")):
        gid = view.canonical("group", value) or ""
        hint = GROUP_HINTS.get(str(value).strip().lower())
        if hint and not view.group(gid):
            gid = hint
        if gid and gid not in ids:
            ids.append(gid)
    # 模型只报品牌时按品牌归属补母集团；只看结构化品牌数组，避免正文顺带提及造成误归属。
    if not ids:
        for name in _as_list(extra_brands) + _as_list(cluster.get("brands")):
            gid = (view.brand(view.canonical("brand", name)) or {}).get("group_id")
            gid = gid or GROUP_HINTS.get(str(name).strip().lower())
            if gid and gid not in ids:
                ids.append(gid)
    return ids


def _brand_names(values: Any, cluster: dict, view: TaxonomyView) -> list[str]:
    names = []
    for value in _as_list(values) or _as_list(cluster.get("brands")):
        entry = view.brand(value) if isinstance(value, str) else None
        name = (entry["name_en"] if entry else None) or str(value)
        if name and name not in names:
            names.append(name)
    return names


def _key_facts(row: Mapping, summary: str) -> list[str]:
    facts = row.get("key_facts")
    if isinstance(facts, (list, tuple)):
        cleaned = [clean_text(fact) for fact in facts if clean_text(fact)]
        if cleaned:
            return cleaned[:3]
    parts = [part.strip() for part in re.split(r"[。；;]\s*", summary) if len(part.strip()) >= 8]
    return parts[:2]


def _rooms(text: str) -> int | None:
    match = ROOMS_RE.search(text or "") or ROOMS_LOOSE_RE.search(text or "")
    return int(match.group(1).replace(",", "")) if match else None


def _properties(text: str) -> int | None:
    match = PROPS_RE.search(text or "")
    value = int(match.group(1)) if match else 0
    return value if 1 <= value <= 200 else None


def _infer_action(text: str, given: Any = None) -> str:
    value = str(given or "").strip().lower()
    if value in ACTION_LABELS:
        return value
    body = (text or "").lower()
    rules = (
        ("acquisition", ("收购", "acquisition", "acquire")),
        ("jv", ("合资", "joint venture", "jv")),
        ("conversion", ("翻牌", "conversion", "rebrand")),
        ("opening", ("开业", "opening", "opens", "launch")),
    )
    return next((action for action, words in rules if any(has_word(body, w) for w in words)), "signing")


def _infer_deal_model(text: str, given: Any = None) -> str:
    value = str(given or "").strip().lower()
    if value in DEAL_MODEL_LABELS:
        return value
    body = (text or "").lower()
    rules = (
        ("partnership", ("partnership", "战略合作", "多品牌")),
        ("jv", ("合资", "joint venture", "jv")),
        ("conversion", ("翻牌", "conversion", "rebrand")),
        ("franchise", ("特许", "franchise")),
        ("management", ("管理合同", "management agreement", "委托管理")),
        ("new_build", ("新建", "new build", "groundbreak", "development")),
    )
    return next((model for model, words in rules if any(has_word(body, w) for w in words)), "undisclosed")


def _expected_open(text: str) -> str | None:
    body = text or ""
    span = OPEN_RANGE_RE.search(body)
    if span and span.group(2) >= span.group(1):
        return f"{span.group(1)}-{span.group(2)}"
    for pattern in (OPEN_CUE_RE, OPEN_HINT_RE):
        match = pattern.search(body)
        if match and match.group(1):
            month = int(match.group(2)) if match.group(2) else 0
            return f"{match.group(1)}-{month:02d}" if 1 <= month <= 12 else match.group(1)
    return None


def _partner(text: str) -> str | None:
    for match in PARTNER_RE.finditer(text or ""):
        value = clean_text(next((group for group in match.groups() if group), "")).strip(" ·-")
        if 2 <= len(value) <= 40 and value not in PARTNER_STOP:
            return value
    return None


def _origin(row: Mapping, cluster: dict, view: TaxonomyView, country_iso: str | None,
            group_id: str | None = None) -> dict:
    iso = str(row.get("origin_iso") or "").upper() or None
    if not iso:
        entry = view.group(group_id or cluster.get("primary_group"))
        if entry and entry.get("camp") in ("china", "global"):
            iso = entry.get("hq_iso")
    if iso and iso == country_iso:
        iso = None
    lat, lng = view.country_coords(iso) if iso else (None, None)
    return {"origin_iso": iso, "origin_city": row.get("origin_city") or (f"{view.country_zh(iso) or iso}总部" if iso else None),
            "origin_lat": lat, "origin_lng": lng}


def _clean_prose(value: Any) -> str:
    parts = [clean_text(p) for p in re.split(r"\n\s*\n", str(value or ""))]
    return "\n\n".join(p for p in parts if p)


def _deep_analysis(row: Mapping, sources: list[dict]) -> dict | None:
    raw = row.get("deep_analysis")
    if not isinstance(raw, Mapping):
        return None
    lede = clean_text(raw.get("lede"))
    deal = _clean_prose(raw.get("deal_structure"))
    comp = _clean_prose(raw.get("competitive_impact"))
    play = _clean_prose(raw.get("china_playbook"))
    risk = _clean_prose(raw.get("risk_redlines"))
    if not any((lede, deal, comp, play)):
        return None
    ev = [{"claim": clean_text(item.get("claim")),
           "source_name": clean_text(item.get("source_name")) or (sources[0]["name"] if sources else ""),
           "tier": str(item.get("tier") or (sources[0]["tier"] if sources else "T2")).upper()}
          for item in raw.get("evidence_points") or []
          if isinstance(item, Mapping) and clean_text(item.get("claim"))]
    return {"read_minutes": max(1, min(8, int(raw.get("read_minutes") or 3))),
            "lede": lede or None, "deal_structure": deal or None, "competitive_impact": comp or None,
            "china_playbook": play or None, "risk_redlines": risk or None, "evidence_points": ev[:5]}


def _build_story(cluster: dict, row: Mapping, *, view: TaxonomyView, taxonomy: Any,
                 edition_date: str, now_iso: str) -> dict:
    evidence = evidence_text(cluster)  # “未披露”只在原始素材明确写明时保留
    title = strip_unsupported_undisclosed(clean_text(row.get("title")), evidence) or cluster["title"]
    summary = strip_unsupported_undisclosed(clean_text(row.get("summary")), evidence) or cluster.get("summary", "")[:500]
    category = str(row.get("category") or cluster.get("category") or "competitor").lower()
    if category not in CATEGORIES:
        category = cluster.get("category") or "competitor"
    country_iso = str(row.get("country_iso") or cluster.get("country_iso") or "").upper() or None
    city = row.get("city") or cluster.get("city")
    lat, lng = _coords(row, cluster, view, taxonomy, country_iso, city)
    groups = _group_ids(row.get("groups"), cluster, view, row.get("brands"))
    entries = [(view.group(gid) or {}) for gid in groups]
    group_names = [entry.get("name_zh") or gid for entry, gid in zip(entries, groups)]
    camp = next((entry.get("camp") for entry in entries if entry.get("camp")), None)
    tier = str(row.get("tier") or "").lower()
    if tier not in TIERS:
        brand_entry = view.brand((cluster.get("brands") or [None])[0])
        tier = (brand_entry or {}).get("tier") or "upscale"
    factor = (str(row.get("factor") or "").strip().lower() or None) if category == "operating" else None
    if cluster.get("is_roundup"):
        category, factor = "market_data", None
    return {
        "event_key": cluster["event_key"], "title": title, "summary": summary,
        "category": category, "category_label": CATEGORY_LABELS.get(category, "竞品大事件"),
        "is_roundup": bool(cluster.get("is_roundup")), "factor": factor,
        "importance": round(float(cluster.get("importance") or 0)),
        "heat": round(float(cluster.get("heat") or 0)), "heat_trend": cluster.get("heat_trend") or "unknown",
        "sea_relevance": round(float(cluster.get("sea_relevance") or 0)),
        "is_deep": bool(cluster.get("is_deep")), "evidence_level": evidence_level(cluster),
        "country_iso": country_iso, "country_zh": view.country_zh(country_iso) or row.get("country_zh"),
        "city": city, "lat": lat, "lng": lng, "groups": groups, "group_names": group_names,
        "brands": _brand_names(row.get("brands"), cluster, view), "tier": tier,
        "published_at": cluster.get("published_at") or now_iso,
        "first_seen_date": cluster.get("first_seen_date") or edition_date, "day_span": int(cluster.get("day_span") or 1),
        "key_facts": clean_fact_list(_key_facts(row, summary), evidence), "outbound_angle": clean_text(row.get("outbound_angle")) or None,
        "iata_code": resolve_iata_code(country_iso, city), "deep_analysis": _deep_analysis(row, cluster["sources"]),
        "sources": [{key: src.get(key) for key in ("name", "tier", "title", "url", "published_at", "via", "link_status")
                     if key in ("name", "tier", "title", "url", "published_at") or src.get(key)} for src in cluster["sources"]],
        "_camp": camp,
    }


def _is_deal(story: dict, cluster: dict) -> bool:
    if cluster.get("is_roundup"):
        return False
    if story["category"] in ("signing", "outbound"):
        return True
    body = f"{story['title']} {story['summary']}".lower()
    return bool(_rooms(body)) and any(has_word(body, word) for word in DEAL_WORDS)


def _build_signing(story: dict, cluster: dict, extra: Mapping, view: TaxonomyView,
                   edition_date: str, order: int) -> dict:
    body = f"{story['title']} {story['summary']}"
    evidence = " ".join([body, str(cluster.get("summary") or "")]
                        + [str(item.get("summary") or "") for item in cluster.get("items") or []])
    rooms = extra.get("rooms") if isinstance(extra.get("rooms"), (int, float)) else _rooms(evidence)
    rooms = int(rooms) if rooms else None
    props = extra.get("properties_count") if isinstance(extra.get("properties_count"), (int, float)) else _properties(body)
    gid = (story["groups"] or [None])[0] or "unknown"
    entry = view.group(gid) or {}
    brand = clean_text(extra.get("brand")) or " / ".join(story["brands"]) or "品牌待核实"
    brand = "品牌待核实" if is_placeholder(brand) else brand
    rooms_text = None if is_placeholder(extra.get("rooms_text")) else clean_text(extra.get("rooms_text"))
    action = _infer_action(body, extra.get("action"))
    deal_model = _infer_deal_model(body, extra.get("deal_model"))
    source = story["sources"][0] if story["sources"] else {}
    return {
        "id": f"sg-{edition_date.replace('-', '')}-{order:02d}", "date": edition_date, "story_id": story["id"],
        "group_id": gid, "group_name": story["group_names"][0] if story["group_names"] else entry.get("name_zh", gid),
        "group_camp": story.get("_camp") or entry.get("camp") or "global", "brand": brand,
        "tier": story["tier"], "tier_label": TIER_LABELS.get(story["tier"], "中高端"),
        "action": action, "action_label": ACTION_LABELS.get(action, "新签约"),
        "deal_model": deal_model, "deal_model_label": DEAL_MODEL_LABELS.get(deal_model, "未披露"),
        "country_iso": story["country_iso"], "country_zh": story["country_zh"], "city": story["city"],
        "iata_code": story.get("iata_code") or resolve_iata_code(story["country_iso"], story["city"]),
        "lat": story["lat"], "lng": story["lng"], "origin_iso": story["origin_iso"],
        "origin_code": resolve_iata_code(story.get("origin_iso"), story.get("origin_city")) if story.get("origin_iso") else None,
        "origin_lat": story["origin_lat"], "origin_lng": story["origin_lng"],
        "rooms": rooms, "rooms_text": f"约{rooms:,}间" if rooms else (rooms_text or None),
        "properties_count": int(props) if props else None,
        "expected_open": clean_text(extra.get("expected_open")) or _expected_open(body),
        "partner": clean_text(extra.get("partner")) or _partner(body),
        "summary": strip_unsupported_undisclosed(clean_text(extra.get("summary")), evidence_text(cluster))
        or (story["key_facts"][0] if story["key_facts"] else story["title"]),
        "source_name": source.get("name"), "source_url": source.get("url"),
        "hotel_name": clean_text(extra.get("hotel_name")) or None, "event_key": story.get("event_key"),
    }


def write_stories(scored: list[dict], *, llm: Any = None, taxonomy: Any = None,
                  edition_date: str, prompt: str | None = None, prompt_hash: str | None = None,
                  now_iso: str | None = None, batch_size: int = 4) -> tuple[list[dict], list[dict]]:
    """把打分后的簇写成简体中文故事卡，并抽取签约台账记录。"""
    view = taxonomy if isinstance(taxonomy, TaxonomyView) else TaxonomyView(taxonomy)
    taxonomy = getattr(taxonomy, "raw", taxonomy) or None
    now_iso = now_iso or iso_utc(parse_ts(edition_date)) or f"{edition_date}T00:00:00Z"
    llm_stories: dict[str, dict] = {}
    llm_signings: dict[str, dict] = {}
    prompt_text, version = "", ""
    if prompt:
        prompt_text, version = _load_prompt(prompt, prompt_hash)
    elif llm is not None and not getattr(llm, "offline", False) and scored:
        try:
            prompt_text, version = _load_prompt(None, None)
        except (FileNotFoundError, ValueError) as exc:
            _log(f"  [write] 提示词不可用，使用确定性成稿：{exc}")
    if llm is not None and not getattr(llm, "offline", False) and scored and prompt_text:
        size = max(1, int(batch_size))
        batches = [scored[i:i + size] for i in range(0, len(scored), size)]

        def run(batch: list[dict]) -> tuple[dict, dict]:
            try:
                data = llm.chat_json(prompt_text, _render(prompt_text, batch), tag=f"write-{batch[0]['cluster_id']}",
                                     prompt_version=version, fallback=lambda: {"stories": [], "signings": []})
                return _parse(data)
            except LLMError as exc:
                _log(f"  [write] 批次 {batch[0]['cluster_id']} 写作失败：{exc}")
                return {}, {}

        with ThreadPoolExecutor(max_workers=max(1, min(getattr(llm, "concurrency", 2), len(batches)))) as pool:
            for stories, signings in pool.map(run, batches):
                llm_stories.update(stories)
                llm_signings.update(signings)

    stories: list[dict] = []
    pairs: list[tuple[dict, dict]] = []
    for index, cluster in enumerate(scored, start=1):
        row = llm_stories.get(cluster["cluster_id"]) or {}
        story = _build_story(cluster, row, view=view, taxonomy=taxonomy,
                             edition_date=edition_date, now_iso=now_iso)
        story.update(_origin(row, cluster, view, story["country_iso"], (story["groups"] or [None])[0]))
        story["id"] = f"st-{edition_date.replace('-', '')}-{index:02d}"
        stories.append(story)
        pairs.append((cluster, story))

    signings: list[dict] = []
    for cluster, story in pairs:
        if not _is_deal(story, cluster):
            continue
        extra = llm_signings.get(cluster["cluster_id"]) or {}
        record = _build_signing(story, cluster, extra, view, edition_date, len(signings) + 1)
        reason = ledger_rejection(record)  # 台账范围：东南亚 + 单一离散事件，见 data-contract §3
        if reason or any(same_event(record, old) for old in signings):
            _log(f"  [write] 签约不入台账 {story['id']}：{reason or '与当日已收录记录为同一事件'}")
            continue
        signings.append(record)
    for story in stories:
        story.pop("_camp", None)
    return stories, signings
