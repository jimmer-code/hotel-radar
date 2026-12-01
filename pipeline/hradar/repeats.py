"""跨日重复抑制：已经报过的事件，没有新事实就不再上版。

问题：同一开业/签约/数据会被不同媒体、不同日期反复报道，14 天事件记忆能认出来
（``event_key`` 相同），但以前只打标签不拦，导致“锦江老挝开业”连上三期头版。

判定同一事件（任一成立）：
1. ``event_key`` 与近 14 天已发布故事相同；
2. 签约与台账里此前收录的事件 ``same_event``；
3. 同一国家且标题高度相似，或标题中等相似且有共同的特征数字。

例外：带来了以前所有报道（含台账字段）都没有的新数字 → 作为“更新”保留，标 ``update_of``。
写作前用 ``prefilter`` 先按 ``event_key`` 剔除没有新报道的簇，省模型调用；
写作后用 ``suppress`` 做完整判定。
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from . import jaccard, parse_ts, tokenize
from .grounding import number_mentions
from .signings import same_event

WINDOW_DAYS = 14
SIM_HIGH, SIM_MID, SIM_ANY_COUNTRY = 0.5, 0.3, 0.8


def load_prior(out_dir: str | Path, edition_date: str, days: int = WINDOW_DAYS) -> dict:
    """读近 ``days`` 天（不含当天）已发布的版次与台账。"""
    out = Path(out_dir)
    anchor = date.fromisoformat(edition_date)
    editions = []
    for path in sorted((out / "editions").glob("????-??-??.json")):
        try:
            day = date.fromisoformat(path.stem)
        except ValueError:
            continue
        if anchor - timedelta(days=days) <= day < anchor:
            try:
                editions.append(json.loads(path.read_text(encoding="utf-8")))
            except (OSError, ValueError):
                continue
    try:
        ledger = json.loads((out / "signings.json").read_text(encoding="utf-8")).get("items") or []
    except (OSError, ValueError, AttributeError):
        ledger = []
    stories = [(e.get("edition"), e.get("generated_at"), s) for e in editions for s in e.get("stories") or []
               if isinstance(s, dict)]
    today = f"sg-{edition_date.replace('-', '')}"  # 当天（同日重跑）收录的签约不算“此前报道”
    return {"stories": stories, "ledger": [r for r in ledger if isinstance(r, dict)
                                           and not str(r.get("id") or "").startswith(today)]}


def _numbers(*texts: Any, years: bool = True) -> set[float]:
    out: set[float] = set()
    for text in texts:
        for mention in number_mentions(text):
            value = max(mention)
            if value >= 10 and (years or not 1990 <= value <= 2040):
                out.add(value)
    return out


def _story_numbers(story: dict) -> set[float]:
    claims = [c.get("text") for c in story.get("claims") or [] if isinstance(c, dict)]
    return _numbers(story.get("title"), story.get("summary"), *(story.get("key_facts") or []), *claims)


def _is_new(value: float, known: set[float]) -> bool:
    return not any(abs(value - k) <= max(0.02 * k, 0.01) for k in known)


def prefilter(clusters: list[dict], prior: dict) -> tuple[list[dict], list[dict]]:
    """写作前：event_key 已发布、且此后没有新报道的簇直接剔除。"""
    published = {}
    for edition, generated_at, story in prior["stories"]:
        key = story.get("event_key")
        if key and (key not in published or str(edition) > str(published[key][0])):
            published[key] = (edition, parse_ts(generated_at))
    kept, dropped = [], []
    for cluster in clusters:
        hit = published.get(cluster.get("event_key"))
        if hit:
            since = hit[1]
            fresh = [it for it in cluster.get("items") or [] if since and parse_ts(it.get("published_at"))
                     and parse_ts(it.get("published_at")) > since]
            if not fresh:
                dropped.append({"cluster_id": cluster.get("cluster_id"), "title": cluster.get("title"),
                                "reason": f"{hit[0]} 已报道，此后无新报道"})
                continue
        kept.append(cluster)
    return kept, dropped


def _matches(story: dict, signing: dict | None, prior: dict) -> list[tuple[str, dict]]:
    hits: list[tuple[str, dict]] = []
    tokens = set(tokenize(story.get("title")))
    nums = _numbers(story.get("title"), story.get("summary"), years=False)
    for edition, _gen, old in prior["stories"]:
        if story.get("event_key") and story.get("event_key") == old.get("event_key"):
            hits.append((str(edition), old))
            continue
        sim = jaccard(tokens, set(tokenize(old.get("title"))))
        same_country = story.get("country_iso") == old.get("country_iso")
        shared = nums & _numbers(old.get("title"), old.get("summary"), years=False)
        if sim >= SIM_ANY_COUNTRY or (same_country and (sim >= SIM_HIGH or (sim >= SIM_MID and shared))):
            hits.append((str(edition), old))
    if signing:
        hits += [(str(row.get("date")), {"signing": row}) for row in prior["ledger"] if same_event(signing, row)]
    return hits


def suppress(stories: list[dict], signings: list[dict], prior: dict) -> tuple[list[dict], list[dict], list[dict]]:
    """写作后：同一事件且无新数字的故事删掉（连同其签约）；有新数字的标 ``update_of``。"""
    by_story = {s.get("story_id"): s for s in signings}
    kept, dropped = [], []
    for story in stories:
        hits = _matches(story, by_story.get(story.get("id")), prior)
        if not hits:
            kept.append(story)
            continue
        known: set[float] = set()
        for _edition, old in hits:
            if "signing" in old:
                row = old["signing"]
                known |= _numbers(row.get("rooms"), row.get("properties_count"), row.get("expected_open"),
                                  row.get("summary"))
            else:
                known |= _story_numbers(old)
        new = {v for v in _story_numbers(story) if _is_new(v, known)}
        first = next((old for _e, old in hits if "signing" not in old), None)
        if new:
            story["update_of"] = {"edition": hits[0][0], "story_id": (first or {}).get("id")}
            kept.append(story)
        else:
            dropped.append({"story_id": story.get("id"), "title": story.get("title"),
                            "reason": f"{hits[0][0]} 已报道同一事件，无新事实"})
    ids = {s.get("id") for s in kept}
    return kept, [s for s in signings if s.get("story_id") in ids], dropped


__all__ = ["load_prior", "prefilter", "suppress"]
