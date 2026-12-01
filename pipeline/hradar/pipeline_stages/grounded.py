"""写作阶段的“摘抄 + 引文”格式：渲染证据、按引文核验并清洗模型输出。

与 ``write.py`` 的分工：这里只处理证据与核验，``write.py`` 负责拼装契约故事卡与签约记录。
规则（见 docs/data-contract.md「事实核验」）：
- 一条事实都核验不了的故事整条不发；
- 标题、摘要、启示、深读逐句检查，句中数字必须出现在已核验引文里；
- 深读只在拿到至少一篇全文时才保留（只有标题/片段时不写长文推演）；
- 签约记录：动作、地点必须有引文支撑；房量、物业数、开业时间、合作方、品牌、酒店名、
  事件日期逐项核验，不过就置空，不再用正则从整簇文本里猜。
"""

from __future__ import annotations

import json
import re
from typing import Any, Mapping

from .. import clean_text
from ..evidence_fetch import evidence_text_full
from ..grounding import (
    country_from_quotes, filter_sentences, norm, numbers_supported, quote_in, verify_action, verify_facts, verify_field,
    verify_location,
)

SOURCE_TEXT_CAP = 3200   # 每篇原文喂给模型的上限（字符）
DEEP_FIELDS = ("deal_structure", "competitive_impact", "china_playbook", "risk_redlines")


def evidence_items(cluster: dict) -> list[dict]:
    return [it for it in cluster.get("evidence_items") or cluster.get("items") or [] if isinstance(it, dict)]


def render_candidate(cluster: dict) -> list[str]:
    """一个候选的证据块：每篇素材编号 s1、s2…，有全文给全文，否则给片段。"""
    lines = [f'  <candidate id="{cluster["cluster_id"]}" evidence="{cluster.get("evidence_status", "lead")}">',
             f"    title: {cluster['title']}", f"    category_hint: {cluster.get('category')}"]
    entities = {"groups": cluster.get("groups") or [], "brands": cluster.get("brands") or [],
                "country_iso": cluster.get("country_iso"), "city": cluster.get("city")}
    lines.append(f"    entities: {json.dumps(entities, ensure_ascii=False)}")
    for i, item in enumerate(evidence_items(cluster)[:4], start=1):
        kind = "full" if item.get("full_text") else "snippet"
        date = item.get("article_date") or item.get("published_at") or ""
        lines.append(f'    <source id="s{i}" publisher="{item.get("publisher") or item.get("source_name")}" '
                     f'tier="{item.get("tier")}" date="{str(date)[:10]}" text="{kind}">')
        lines.append(f"      title: {item.get('title')}")
        body = item.get("full_text") or item.get("summary") or ""
        lines.append("      " + str(body)[:SOURCE_TEXT_CAP].replace("\n", "\n      "))
        lines.append("    </source>")
    lines.append("  </candidate>")
    return lines


def _src_url(cluster: dict, src: Any) -> str | None:
    match = re.fullmatch(r"s(\d+)", str(src or "").strip())
    items = evidence_items(cluster)
    if match and 1 <= int(match.group(1)) <= len(items):
        return items[int(match.group(1)) - 1].get("url")
    return None


def _clean_prose(text: Any, quotes: list[str]) -> tuple[str | None, list[str]]:
    kept, dropped = filter_sentences(text, quotes)
    return (kept or None), dropped


def ground_story(cluster: dict, row: Mapping, view: Any) -> tuple[dict | None, dict]:
    """核验一条模型故事输出。返回 (清洗后的 row 或 None=整条不发, 核验报告)。"""
    evidence = norm(evidence_text_full(cluster))
    facts, bad = verify_facts(row.get("facts") or row.get("key_facts"), evidence)
    report: dict = {"facts_ok": len(facts), "facts_bad": bad, "dropped": []}
    if not facts:
        report["reason"] = "没有任何一条事实能在原文中找到引文"
        return None, report
    iso, city = verify_location(row.get("location"), evidence, view)
    quotes = [f["quote"] for f in facts]
    if not iso:
        iso = country_from_quotes(quotes, view)
    loc = row.get("location") if isinstance(row.get("location"), Mapping) else {}
    loc_claim = None
    if iso and loc.get("quote"):  # 地点引文也支撑了标题/摘要里的数字，必须进 claims，闸门才能复核
        quotes.append(clean_text(loc.get("quote")))
        loc_claim = {"text": f"地点：{city or iso}", "quote": clean_text(loc.get("quote")), "src": loc.get("src")}

    out = dict(row)
    title = clean_text(row.get("title"))
    if not title or not numbers_supported(title, quotes):
        report["dropped"].append(f"标题：{title}")
        parts = [p for p in re.split(r"[，,；;]", title) if p.strip() and numbers_supported(p, quotes)]
        title = "，".join(parts) if len("".join(parts)) >= 8 else facts[0]["text"][:40]
    summary, dropped = _clean_prose(row.get("summary"), quotes)
    report["dropped"] += dropped
    angle, dropped = _clean_prose(row.get("outbound_angle"), quotes)
    report["dropped"] += dropped
    out.update(title=title, summary=summary or "。".join(f["text"].rstrip("。") for f in facts[:3]) + "。",
               key_facts=[f["text"] for f in facts[:4]], outbound_angle=angle,
               country_iso=iso, city=city if iso else None)

    groups_found, brands_found = view.scan_names(evidence)
    out["groups"] = [g for g in (row.get("groups") or []) if (view.canonical("group", g) or g) in groups_found
                     or any((view.brand(b) or {}).get("group_id") == (view.canonical("group", g) or g) for b in brands_found)]
    out["brands"] = [b for b in (row.get("brands") or []) if norm(b) and (norm(b) in evidence
                                                                         or view.canonical("brand", b) in brands_found)]
    out["deep_analysis"] = _ground_deep(row.get("deep_analysis"), cluster, quotes, facts, report)
    out["claims"] = [{"text": f["text"], "quote": f["quote"], "url": _src_url(cluster, f.get("src"))}
                     for f in facts + ([loc_claim] if loc_claim else [])]
    return out, report


def _ground_deep(raw: Any, cluster: dict, quotes: list[str], facts: list[dict], report: dict) -> dict | None:
    if not isinstance(raw, Mapping) or cluster.get("evidence_status") != "full":
        return None
    deep = dict(raw)
    lede, dropped = _clean_prose(raw.get("lede"), quotes)
    deep["lede"] = lede
    report["dropped"] += dropped
    for key in DEEP_FIELDS:
        deep[key], dropped = _clean_prose(raw.get(key), quotes)
        report["dropped"] += dropped
    deep["evidence_points"] = [{"claim": f["text"], "quote": f["quote"]} for f in facts[:5]]
    return deep if any(deep.get(k) for k in DEEP_FIELDS) else None


def _event_date(field: Any, evidence: str) -> str | None:
    """事件日期只核验月、日（引文常不带年份）；年份按版次年份由调用方补全检查。"""
    if not isinstance(field, Mapping) or not quote_in(field.get("quote"), evidence):
        return None
    value = str(field.get("value") or "")
    match = re.fullmatch(r"(20\d{2})-(\d{2})-(\d{2})", value)
    if not match:
        return None
    month_day = f"{int(match.group(2))}月{int(match.group(3))}日"
    return value if numbers_supported(month_day, [clean_text(field.get("quote"))]) else None


def ground_signing(extra: Mapping, cluster: dict, facts_quotes: list[str]) -> tuple[dict | None, dict]:
    """核验签约字段，返回 (纯值字段 dict 或 None=不出签约, 报告)。"""
    evidence = norm(evidence_text_full(cluster))
    action = verify_action(extra.get("action"), evidence)
    report: dict = {"action": action}
    if not action:
        report["reason"] = "签约动作没有原文引文支撑"
        return None, report
    fields = {
        "action": action,
        "rooms": verify_field(extra.get("rooms"), evidence, numeric=True),
        "properties_count": verify_field(extra.get("properties_count"), evidence, numeric=True),
        "expected_open": verify_field(extra.get("expected_open"), evidence, numeric=True),
        "partner": verify_field(extra.get("partner"), evidence, name=True),
        "brand": verify_field(extra.get("brand"), evidence, name=True),
        "hotel_name": verify_field(extra.get("hotel_name"), evidence, name=True),
        "deal_model": verify_field(extra.get("deal_model"), evidence) or "undisclosed",
        "event_date": _event_date(extra.get("event_date"), evidence),
    }
    quotes = facts_quotes + [clean_text(v.get("quote")) for v in extra.values()
                             if isinstance(v, Mapping) and quote_in(v.get("quote"), evidence)]
    summary, dropped = filter_sentences(extra.get("summary"), quotes)
    fields["summary"] = summary or None
    fields["_grounded"] = True
    report.update(dropped=dropped, nulled=[k for k, v in fields.items() if v is None])
    return fields, report


__all__ = ["render_candidate", "ground_story", "ground_signing", "evidence_items"]
