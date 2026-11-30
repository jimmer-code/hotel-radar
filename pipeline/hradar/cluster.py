"""纯 Python 混合聚类：双语词元 + 集团/品牌/城市实体 + TF-IDF 余弦，带 14 天滚动事件记忆。

汇总稿（is_roundup）永远独立成簇；`heat_trend` 只用"昨天与今天都成功"的源做可比口径。
"""

from __future__ import annotations

import hashlib
import json
import math
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping

from . import (
    TIER_WEIGHT, TaxonomyView, as_list, clean_text, iso_utc, jaccard, parse_ts, slugify,
    tokenize, unpack_matches,
)
from . import config
from .geo_hints import title_destination
from .gnews import is_google_news

MERGE_THRESHOLD = 0.50
MEMORY_DAYS = 14


# ---------- 相似度 ----------
class _Corpus:
    def __init__(self, texts: list[str]):
        self.tfs = [Counter(tokenize(text)) for text in texts]
        df: Counter = Counter()
        for tf in self.tfs:
            df.update(set(tf))
        total = max(1, len(texts))
        self.idf = {word: math.log((1 + total) / (1 + count)) + 1.0 for word, count in df.items()}
        self.vectors = [self._vector(tf) for tf in self.tfs]

    def _vector(self, tf: Counter) -> dict:
        raw = {word: (1 + math.log(count)) * self.idf.get(word, 1.0) for word, count in tf.items()}
        norm = math.sqrt(sum(value * value for value in raw.values())) or 1.0
        return {word: value / norm for word, value in raw.items()}

    def cosine(self, i: int, j: int) -> float:
        a, b = self.vectors[i], self.vectors[j]
        if len(a) > len(b):
            a, b = b, a
        return sum(value * b.get(word, 0.0) for word, value in a.items())


def _entity_score(a: dict, b: dict) -> float:
    ea, eb = a["entities"], b["entities"]
    score = 0.0
    if ea["groups"] and eb["groups"] and set(ea["groups"]) & set(eb["groups"]):
        score = 1.0
    elif ea["brands"] and eb["brands"] and set(ea["brands"]) & set(eb["brands"]):
        score = 0.6
    if ea["city"] and ea["city"] == eb["city"]:
        score = max(score, 0.75)
    elif ea["country_iso"] and ea["country_iso"] == eb["country_iso"]:
        score = max(score, 0.3)
    return score


def _pair_score(a: dict, b: dict, corpus: _Corpus, i: int, j: int) -> float:
    if a["is_roundup"] or b["is_roundup"]:
        return 0.0
    title_j = jaccard(set(a["title_tokens"]), set(b["title_tokens"]))
    cosine, entity = corpus.cosine(i, j), _entity_score(a, b)
    score = 0.45 * title_j + 0.35 * cosine + 0.20 * entity
    ga, gb = set(a["entities"]["groups"]), set(b["entities"]["groups"])
    if entity >= 0.9 and (title_j >= 0.12 or cosine >= 0.25):
        score += 0.12
    if ga and gb and not (ga & gb):
        score -= 0.15
    return score


# ---------- 归一化、分簇与排序 ----------
def normalize_item(raw: Any) -> dict:
    item = raw if isinstance(raw, Mapping) else {}
    source = item.get("source") if isinstance(item.get("source"), Mapping) else {}
    name = item.get("source_name") or item.get("source") or item.get("feed") or source.get("name") or "未知来源"
    if not isinstance(name, str):
        name = source.get("name") or "未知来源"
    tier = str(item.get("tier") or item.get("source_tier") or source.get("tier") or "T3").upper()
    published = item.get("published_at") or item.get("published") or item.get("date") or ""
    url = str(item.get("url") or item.get("link") or "").strip()
    return {
        "source_id": str(item.get("source_id") or item.get("source_key") or source.get("id") or slugify(name)),
        "source_name": clean_text(name),
        "tier": tier if tier in TIER_WEIGHT else "T3",
        "title": clean_text(item.get("title") or item.get("headline")),
        "summary": clean_text(item.get("summary") or item.get("excerpt") or item.get("description") or item.get("content")),
        "url": url,
        "link_status": item.get("link_status") or ("aggregator" if is_google_news(url) else "direct"),
        "publisher": clean_text(item.get("publisher")) if item.get("via") else None, "via": item.get("via"),
        "published_at": str(published),
        "published_ts": parse_ts(published),
        "is_roundup": bool(item.get("is_roundup") or item.get("roundup") or item.get("is_aggregate")),
        "is_official": bool(item.get("is_official") or item.get("official") or source.get("official")),
        "alt_source_ids": [str(sid) for sid in as_list(item.get("also_seen_in")) if str(sid).strip()],
    }


def _item_entities(title: str, summary: str, view: TaxonomyView) -> dict:
    text = f"{title} {summary}".strip()
    groups, brands = view.scan_names(text)
    try:
        from .industry import match_group_and_brands

        found_groups, found_brands = unpack_matches(match_group_and_brands(text, view.raw))
        groups |= {view.canonical("group", g) for g in found_groups}
        brands |= {view.canonical("brand", b) for b in found_brands}
    except Exception:  # industry 未就绪或返回异常时只用本地扫描
        pass
    # 标题地理优先：避免正文提到"新加坡亚太总部"劫持越南/泰国签约标题
    country_iso, city, lat, lng = view.find_city(title)
    source_markets, destination = title_destination(title, view)
    if source_markets:  # 标题里的客源国不是事件地：只认剩下唯一的目的地国，否则留空
        if country_iso != destination:
            country_iso, city, lat, lng = destination, None, None, None
        if not country_iso:
            body = view.find_city(summary)
            if body[0] and body[0] not in source_markets:
                country_iso, city, lat, lng = body
    elif not country_iso:
        title_country = view.find_country(title)
        body_iso, body_city, body_lat, body_lng = view.find_city(summary)
        if title_country:
            if body_iso == title_country:
                country_iso, city, lat, lng = body_iso, body_city, body_lat, body_lng
            else:
                country_iso = title_country
        else:
            country_iso, city, lat, lng = body_iso, body_city, body_lat, body_lng
            if not country_iso:
                country_iso = view.find_country(summary)
    return {
        "groups": sorted(g for g in groups if g), "brands": sorted(b for b in brands if b),
        "country_iso": country_iso, "city": city, "lat": lat, "lng": lng,
    }


def _source_entry(item: dict, primary_names: list[str]) -> dict:
    official = item["is_official"] or any(
        alias and alias.lower() in item["source_name"].lower() for alias in primary_names if alias
    )
    via = item.get("via") if item.get("link_status") != "direct" else None
    return {
        "name": item.get("publisher") or item["source_name"], "tier": item["tier"], "title": item["title"],
        "url": item["url"], "published_at": item["published_at"] or None, "summary": item["summary"],
        "official": official, "via": via, "link_status": item.get("link_status"),
    }


def _source_sort_key(src: dict) -> tuple:
    rank = {"T1": 1, "T2": 2, "T3": 3}.get(src["tier"], 4)
    ts = parse_ts(src.get("published_at"))
    return (rank, 0 if src["official"] else 1, -len(src.get("summary") or ""), ts.timestamp() if ts else float("inf"))


def _finalize_cluster(members: list[dict], indices: list[int], view: TaxonomyView) -> dict:
    epoch = datetime.min.replace(tzinfo=timezone.utc)
    members = sorted(members, key=lambda it: it["published_ts"] or epoch, reverse=True)
    best = max(members, key=lambda it: TIER_WEIGHT[it["tier"]] * 100 + min(len(it["title"]), 120))
    group_weights: Counter = Counter()
    brands: set = set()
    country_iso = city = lat = lng = None
    for item in members:
        ent = item["entities"]
        for gid in ent["groups"]:
            group_weights[gid] += TIER_WEIGHT[item["tier"]]
        brands.update(ent["brands"])
        if not country_iso and ent["country_iso"]:
            country_iso, city, lat, lng = ent["country_iso"], ent["city"], ent["lat"], ent["lng"]
    groups = [gid for gid, _ in group_weights.most_common()]
    primary = groups[0] if groups else None
    entry = view.group(primary) if primary else None
    primary_names = [entry["name_en"], entry["name_zh"]] if entry else []
    sources, seen = [], set()
    for item in members:
        key = item["url"] or (item["source_name"], item["title"])
        if key not in seen:
            seen.add(key)
            sources.append(_source_entry(item, primary_names))
    sources.sort(key=_source_sort_key)
    summaries = []
    for item in members:
        if item["summary"] and item["summary"] not in summaries:
            summaries.append(item["summary"])
    published = max((it["published_ts"] for it in members if it["published_ts"]), default=None)
    primary_ids = {item["source_id"] for item in members}
    alt_ids = {sid for item in members for sid in item["alt_source_ids"]} - primary_ids
    source_count = len({src["name"] for src in sources}) + len(alt_ids)
    return {
        "title": best["title"], "summary": " ".join(summaries[:4])[:1200], "items": members, "indices": indices,
        "sources": sources, "source_count": source_count,
        "groups": groups, "brands": sorted(brands), "primary_group": primary,
        "country_iso": country_iso, "city": city, "lat": lat, "lng": lng,
        "is_roundup": all(item["is_roundup"] for item in members),
        "published_at": iso_utc(published), "published_ts": published,
        "tier_counts": dict(Counter(item["tier"] for item in members)), "title_tokens": tokenize(best["title"]),
    }


def cluster_items(items: list[dict], view: TaxonomyView) -> list[dict]:
    epoch = datetime.min.replace(tzinfo=timezone.utc)
    prepared = []
    for idx, raw in enumerate(items):
        item = dict(raw)
        item["entities"] = _item_entities(item["title"], item["summary"], view)
        item["title_tokens"] = tokenize(item["title"])
        item["index"] = idx
        prepared.append(item)
    corpus = _Corpus([f"{it['title']} {it['summary']}" for it in prepared])
    clusters: list[dict] = []
    for item in sorted(prepared, key=lambda it: it["published_ts"] or epoch, reverse=True):
        best_cluster, best_score = None, 0.0
        if not item["is_roundup"]:
            for cluster in clusters:
                if cluster["is_roundup"]:
                    continue
                for other in cluster["items"]:
                    score = _pair_score(item, other, corpus, item["index"], other["index"])
                    if score > best_score:
                        best_score, best_cluster = score, cluster
        if best_cluster is not None and best_score >= MERGE_THRESHOLD:
            best_cluster["items"].append(item)
            best_cluster["indices"].append(item["index"])
        else:
            clusters.append({"items": [item], "indices": [item["index"]], "is_roundup": item["is_roundup"]})
    finalized = [_finalize_cluster(c["items"], c["indices"], view) for c in clusters]
    finalized.sort(key=lambda c: c["published_ts"] or epoch, reverse=True)
    for order, cluster in enumerate(finalized, start=1):
        cluster["cluster_id"] = f"c{order:02d}"
    return finalized


# ---------- 14 天事件记忆 ----------
def _load_state(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("events"), Mapping):
            data.setdefault("source_clock", {})
            return data
    except (OSError, ValueError):
        pass
    return {"version": 1, "events": {}, "source_clock": {}}


def _write_state(path: Path, state: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(f".{path.suffix.lstrip('.')}.tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)


def _ok_source_ids(health: Any, items: list[dict]) -> set[str]:
    ids: set[str] = set()
    if isinstance(health, Mapping):
        for key in ("ok_sources", "sources_ok", "ok"):
            value = health.get(key)
            if isinstance(value, (list, tuple, set)):
                for entry in value:
                    ids.add(str(entry.get("id") if isinstance(entry, Mapping) else entry))
        for entry in as_list(health.get("sources")):
            if isinstance(entry, Mapping) and (entry.get("ok") is True or str(entry.get("status", "")).lower() == "ok"):
                ids.add(str(entry.get("id") or entry.get("source_id") or entry.get("name") or ""))
        status = health.get("source_status")
        if isinstance(status, Mapping):
            for source_id, row in status.items():
                if isinstance(row, Mapping) and (row.get("ok") is True or str(row.get("status", "")).lower() == "ok"):
                    ids.add(str(source_id))
    ids.discard("")
    return ids or {item["source_id"] for item in items}


def _new_event_key(cluster: dict) -> str:
    base = cluster["primary_group"] or (cluster["brands"][0] if cluster["brands"] else "hotel-market")
    signature = hashlib.sha256(" ".join(sorted(cluster["title_tokens"])).encode("utf-8")).hexdigest()[:6]
    place = (cluster["country_iso"] or "").lower()
    return "-".join(part for part in (slugify(base), place, signature) if part)


def _match_event(cluster: dict, events: Mapping, today: date) -> str | None:
    c_tokens = set(cluster["title_tokens"])
    best_key, best_score, best_title = None, 0.0, 0.0
    best_same_group = best_same_city = False
    for key, event in events.items():
        try:
            last = date.fromisoformat(str(event.get("last_seen_date") or ""))
        except ValueError:
            last = today
        if (today - last).days > MEMORY_DAYS:
            continue
        e_tokens = set(event.get("tokens") or tokenize(str(event.get("title") or "")))
        title_j = jaccard(c_tokens, e_tokens)
        same_group = bool(set(cluster["groups"]) & set(event.get("groups") or []))
        if not (same_group or title_j >= 0.35):
            continue
        same_city = bool(cluster["city"] and cluster["city"] == event.get("city"))
        score = 0.55 * title_j + 0.30 * same_group + 0.10 * same_city + 0.05 * bool(
            cluster["country_iso"] and cluster["country_iso"] == event.get("country_iso")
        )
        if score > best_score:
            best_key, best_score, best_title = key, score, title_j
            best_same_group, best_same_city = same_group, same_city
    if not best_key:
        return None
    if best_score >= 0.62 or best_title >= 0.70 or (best_same_group and best_same_city and best_title >= 0.30):
        return best_key
    return None


def _heat_trend(event: dict, today: str, by_source: Mapping, today_ok: set, clock: Mapping) -> str:
    prev_dates = sorted(day for day in event.get("days", {}) if day < today)
    if not prev_dates:
        if event.get("first_seen_date") != today:
            return "unknown"
        return "flat" if today in event.get("days", {}) else "new"
    prev_date = prev_dates[-1]
    comparable = today_ok & set(clock.get(prev_date) or [])
    if not comparable:
        return "unknown"
    today_heat = float(sum(float(by_source.get(sid, 0)) for sid in comparable))
    prev_heat = float(sum(float(event["days"][prev_date].get("by_source", {}).get(sid, 0)) for sid in comparable))
    if prev_heat <= 0:
        return "up" if today_heat > 0 else "flat"
    ratio = today_heat / prev_heat
    return "up" if ratio >= 1.15 else "down" if ratio <= 0.87 else "flat"


def update_event_memory(clusters: list[dict], state: dict, edition_date: str, today_ok: set[str]) -> dict:
    events = state.setdefault("events", {})
    clock = state.setdefault("source_clock", {})
    today = date.fromisoformat(edition_date)
    used_today: set[str] = set()
    new_count = recurring = 0
    for cluster in clusters:
        if cluster["is_roundup"]:
            cluster.update({"event_key": _new_event_key(cluster), "first_seen_date": edition_date,
                            "day_span": 1, "heat_trend": "unknown", "heat_raw": 0.0})
            continue
        key = _match_event(cluster, events, today)
        if not key or key in used_today:
            key, suffix = _new_event_key(cluster), 2
            while key in events or key in used_today:
                key = f"{_new_event_key(cluster)}-{suffix}"
                suffix += 1
        used_today.add(key)
        event = events.get(key)
        by_source: Counter = Counter()
        for item in cluster["items"]:
            by_source[item["source_id"]] += TIER_WEIGHT[item["tier"]]
            for alt_id in item["alt_source_ids"]:
                by_source[alt_id] += 1.0
        if event is None:
            event = {
                "event_key": key, "first_seen_date": edition_date, "last_seen_date": edition_date,
                "day_span": 1, "title": cluster["title"], "tokens": sorted(set(cluster["title_tokens"]))[:60],
                "groups": cluster["groups"], "brands": cluster["brands"],
                "country_iso": cluster["country_iso"], "city": cluster["city"], "days": {},
            }
            events[key] = event
            cluster["heat_trend"] = "new"
            new_count += 1
        else:
            cluster["heat_trend"] = _heat_trend(event, edition_date, by_source, today_ok, clock)
            recurring += 1
            event.update({
                "title": cluster["title"], "tokens": sorted(set(cluster["title_tokens"]))[:60],
                "groups": cluster["groups"] or event.get("groups") or [],
                "brands": cluster["brands"] or event.get("brands") or [],
                "country_iso": cluster["country_iso"] or event.get("country_iso"),
                "city": cluster["city"] or event.get("city"),
            })
        first = str(event.get("first_seen_date") or edition_date)
        try:
            event["day_span"] = (today - date.fromisoformat(first)).days + 1
        except ValueError:
            event["day_span"] = 1
        event["last_seen_date"] = edition_date
        existing = event["days"].get(edition_date, {}).get("by_source", {})
        merged = Counter({str(k): float(v) for k, v in existing.items()})
        for sid, weight in by_source.items():  # 同日重跑取并集最大值，避免重复累加
            merged[sid] = max(float(merged.get(sid, 0.0)), float(weight))
        event["days"][edition_date] = {"by_source": dict(merged), "heat": round(sum(merged.values()), 2)}
        cluster.update({
            "event_key": key, "first_seen_date": first, "day_span": event["day_span"],
            "heat_raw": round(sum(by_source.values()), 2),
        })
    cutoff = today.toordinal() - MEMORY_DAYS
    for key in list(events):
        try:
            alive = date.fromisoformat(str(events[key].get("last_seen_date") or "")).toordinal() >= cutoff
        except ValueError:
            alive = False
        if not alive:
            events.pop(key, None)
    for day in list(clock):
        try:
            if date.fromisoformat(day).toordinal() < cutoff:
                clock.pop(day, None)
        except ValueError:
            clock.pop(day, None)
    clock[edition_date] = sorted(today_ok)
    return {"events_total": len(events), "new_events": new_count, "recurring_events": recurring,
            "comparable_sources": len(today_ok)}


def build_clusters(items: Iterable[Any], *, taxonomy: Any = None, state_dir: str | Path | None = None,
                   edition_date: str | None = None, health: Any = None,
                   now: datetime | None = None) -> tuple[list[dict], dict]:
    """把抓取条目聚成故事簇并更新 14 天事件记忆，返回 (clusters, memory_summary)。"""
    view = taxonomy if isinstance(taxonomy, TaxonomyView) else TaxonomyView(taxonomy)
    edition_date = edition_date or config.edition_date_today(now)
    normalized = [item for item in (normalize_item(raw) for raw in items) if item["title"]]
    clusters = cluster_items(normalized, view)
    state_path = Path(state_dir or config.STATE_DIR) / "events_14d.json"
    state = _load_state(state_path)
    summary = update_event_memory(clusters, state, edition_date, _ok_source_ids(health, normalized))
    summary.update({"state_file": str(state_path), "clusters": len(clusters)})
    try:
        _write_state(state_path, state)
    except OSError as exc:
        summary["state_error"] = str(exc)
    return clusters, summary
