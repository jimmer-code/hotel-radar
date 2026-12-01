"""每日版次落盘与滚动归档。

所有文件原子写入：先写同目录 `.tmp`，再 ``os.replace`` 覆盖目标，避免
cron 发布过程中前端读到半截 JSON/XML。
"""

from __future__ import annotations

import json
import os
import re
from datetime import date, datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

WINDOW_DAYS = 90
DEFAULT_SITE_URL = "https://hotel.acity.me"


def atomic_write_bytes(path: str | Path, data: bytes) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(target.name + ".tmp")
    try:
        with tmp.open("wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, target)
    finally:
        if tmp.exists():
            tmp.unlink()


def atomic_write_text(path: str | Path, text: str) -> None:
    atomic_write_bytes(path, text.encode("utf-8"))


def write_json_atomic(path: str | Path, payload: dict) -> None:
    atomic_write_text(path, json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=False) + "\n")


def _load_json(path: Path) -> dict | None:
    try:
        with path.open("r", encoding="utf-8") as fh:
            value = json.load(fh)
        return value if isinstance(value, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def load_previous_edition(out_dir: str | Path) -> dict | None:
    """读取当前 latest.json；不存在或损坏时返回 None。"""
    return _load_json(Path(out_dir) / "latest.json")


def _parse_dt(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, str) and value.strip():
        try:
            dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
    else:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _parse_date(value: Any) -> date | None:
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value[:10])
        except ValueError:
            return None
    return None


def _rfc822(value: Any, fallback: datetime) -> str:
    return format_datetime(_parse_dt(value) or fallback, usegmt=False)


def _first_source_url(story: dict) -> str | None:
    for source in story.get("sources") or []:
        if isinstance(source, dict) and isinstance(source.get("url"), str) and source["url"].startswith(("http://", "https://")):
            return source["url"]
    return None


def render_rss(edition: dict, site_url: str = DEFAULT_SITE_URL) -> str:
    """渲染标准 RSS 2.0，最多输出当日热度最高/排序前 20 条故事。"""
    generated = _parse_dt(edition.get("generated_at")) or datetime.now(timezone.utc)
    site_url = site_url.rstrip("/")
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0">',
        "  <channel>",
        "    <title>旅界雷达 hotel-radar</title>",
        f"    <link>{escape(site_url)}</link>",
        "    <description>东南亚与全球酒店行业每日情报</description>",
        "    <language>zh-CN</language>",
        f"    <lastBuildDate>{_rfc822(edition.get('generated_at'), generated)}</lastBuildDate>",
    ]
    stories = [s for s in edition.get("stories") or [] if isinstance(s, dict)][:20]
    for story in stories:
        title = escape(str(story.get("title") or "未命名动态"))
        summary = escape(str(story.get("summary") or ""))
        link = _first_source_url(story) or site_url
        guid = escape(f"hotel-radar-{edition.get('edition', '')}-{story.get('id', len(lines))}")
        category = escape(str(story.get("category_label") or story.get("category") or "行业动态"))
        lines.extend([
            "    <item>",
            f"      <title>{title}</title>",
            f"      <link>{escape(link)}</link>",
            f"      <guid isPermaLink=\"false\">{guid}</guid>",
            f"      <pubDate>{_rfc822(story.get('published_at'), generated)}</pubDate>",
            f"      <category>{category}</category>",
            f"      <description>{summary}</description>",
            "    </item>",
        ])
    lines.extend(["  </channel>", "</rss>", ""])
    return "\n".join(lines)


def render_llms_txt(edition: dict, catalog: dict | None = None, site_url: str = DEFAULT_SITE_URL) -> str:
    """渲染给 AI Agent 直接读取的 Markdown 摘要索引。"""
    site_url = site_url.rstrip("/")
    summary = edition.get("summary") if isinstance(edition.get("summary"), dict) else {}
    metrics = summary.get("metrics") if isinstance(summary.get("metrics"), dict) else {}
    lines = [
        "# 旅界雷达 hotel-radar",
        "",
        f"> {summary.get('headline') or '东南亚与全球酒店行业每日情报'}",
        "",
        "## 今日摘要",
        "",
        f"- 版次：{edition.get('edition', '未知')}（生成时间：{edition.get('generated_at', '未知')}）",
        f"- 故事 {metrics.get('stories_count', 0)} 条；东南亚相关 {metrics.get('sea_stories_count', 0)} 条；新签约/开业 {metrics.get('new_signings_count', 0)} 条；经营信号 {metrics.get('operating_signals_count', 0)} 条",
        f"- 数据入口：{site_url}/data/latest.json；签约台账：{site_url}/data/signings.json；RSS：{site_url}/feed.xml",
        "",
        str(summary.get("overview") or ""),
        "",
        "## 今日重点故事",
        "",
    ]
    for story in [s for s in edition.get("stories") or [] if isinstance(s, dict)][:12]:
        fact = "；".join(str(x) for x in (story.get("key_facts") or [])[:2])
        lines.append(f"- **{story.get('title', '未命名动态')}**（{story.get('country_zh') or story.get('country_iso') or '跨区域'}，重要性 {story.get('importance', '—')}）：{story.get('summary', '')}")
        if fact:
            lines.append(f"  - 关键事实：{fact}")

    lines.extend(["", "## 今日签约与开业", ""])
    signings = [s for s in edition.get("signings_today") or [] if isinstance(s, dict)]
    if not signings:
        lines.append("- 今日未监测到可确认的新签约或开业。")
    for row in signings:
        lines.append(
            f"- {row.get('date', '')}｜{row.get('group_name', '')}｜{row.get('brand', '')}｜"
            f"{row.get('country_zh', '')}{row.get('city', '')}｜{row.get('action_label') or row.get('action', '')}｜"
            f"{row.get('rooms_text') or '房量待核实'}｜{row.get('summary', '')}"
        )

    factors = edition.get("operating_factors") if isinstance(edition.get("operating_factors"), dict) else {}
    lines.extend(["", "## 六大经营要素", "", str(factors.get("overview") or "")])
    for factor in factors.get("factors") or []:
        if isinstance(factor, dict):
            lines.append(f"- {factor.get('label', factor.get('key', ''))}：{factor.get('signal_label', factor.get('signal', ''))}。{factor.get('summary', '')}")

    lines.extend(["", "## 出海启示", ""])
    for insight in [x for x in edition.get("outbound_insights") or [] if isinstance(x, dict)]:
        lines.extend([
            f"### {insight.get('title', '出海启示')}",
            "",
            str(insight.get("thesis") or ""),
            "",
            f"- 行动建议：{insight.get('action_for_china', '')}",
            f"- 风险观察：{insight.get('risk_watch', '')}",
            "",
        ])

    if isinstance(catalog, dict):
        groups = [g for g in catalog.get("groups") or [] if isinstance(g, dict)]
        if groups:
            lines.extend(["", "## 头部集团规模参照", ""])
            for group in groups[:10]:
                lines.append(
                    f"- {group.get('name_zh', '')}：全球 {group.get('global_properties', '—')} 家 / "
                    f"{group.get('global_rooms', '—')} 间客房（{group.get('as_of', '口径未知')}）"
                )
    lines.extend(["", "---", "由 hotel-radar pipeline 生成；数字以 data/latest.json 与来源链接为准。", ""])
    return "\n".join(lines)


def merge_signing_ledger(existing: list[dict], new_items: list[dict], anchor: date) -> list[dict]:
    """合并旧台账与当日签约：按收录范围过滤、按事件指纹去重，只保留 anchor 往前 90 天。

    旧台账同样重新过滤与去重，历史上混入的非东南亚/非离散/重复记录会在下一轮自动清掉。
    """
    from .signings import clean_ledger, load_overrides

    rows = [row for row in [*existing, *new_items] if isinstance(row, dict)]
    kept, _rejected = clean_ledger(rows, anchor=anchor, window_days=WINDOW_DAYS, overrides=load_overrides())
    return kept


def _existing_signings(out_dir: Path, prev_state: dict | None) -> list[dict]:
    """合并显式 prev_state 与磁盘 90 天台账；去重在 merge_signing_ledger 中完成。"""
    rows: list[dict] = []
    if isinstance(prev_state, dict):
        direct = prev_state.get("signings")
        if isinstance(direct, list):
            rows.extend(x for x in direct if isinstance(x, dict))
        elif isinstance(direct, dict) and isinstance(direct.get("items"), list):
            rows.extend(x for x in direct["items"] if isinstance(x, dict))
        if isinstance(prev_state.get("signings_today"), list):
            rows.extend(x for x in prev_state["signings_today"] if isinstance(x, dict))
    payload = _load_json(out_dir / "signings.json") or {}
    rows.extend(x for x in payload.get("items") or [] if isinstance(x, dict))
    return rows


def _existing_index(out_dir: Path, prev_state: dict | None) -> dict:
    if isinstance(prev_state, dict) and isinstance(prev_state.get("index"), dict):
        return prev_state["index"]
    return _load_json(out_dir / "index.json") or {"schema_version": 1, "editions": [], "weekly": []}


def _index_entry(edition: dict) -> dict:
    summary = edition.get("summary") if isinstance(edition.get("summary"), dict) else {}
    metrics = summary.get("metrics") if isinstance(summary.get("metrics"), dict) else {}
    edition_id = str(edition.get("edition") or "")
    return {
        "edition": edition_id,
        "headline": summary.get("headline") or "",
        "stories_count": metrics.get("stories_count", len(edition.get("stories") or [])),
        "new_signings_count": metrics.get("new_signings_count", len(edition.get("signings_today") or [])),
        "path": f"data/editions/{edition_id}.json",
    }


def _update_index(old_index: dict, edition: dict, anchor: date) -> dict:
    cutoff = anchor - timedelta(days=WINDOW_DAYS)
    current = _index_entry(edition)
    rows = [r for r in old_index.get("editions") or [] if isinstance(r, dict) and r.get("edition") != current["edition"]]
    rows.append(current)
    fresh = []
    for row in rows:
        day = _parse_date(row.get("edition"))
        if day is None or day >= cutoff:
            fresh.append(row)
    fresh.sort(key=lambda r: str(r.get("edition") or ""), reverse=True)
    index = dict(old_index)
    index.update({
        "schema_version": 2,
        "latest": str(edition.get("edition") or (fresh[0].get("edition") if fresh else "")),
        "editions": fresh,
        "weekly": old_index.get("weekly") if isinstance(old_index.get("weekly"), list) else [],
    })
    return index


def _prune_editions(editions_dir: Path, anchor: date) -> None:
    cutoff = anchor - timedelta(days=WINDOW_DAYS)
    if not editions_dir.exists():
        return
    for path in editions_dir.glob("????-??-??.json"):
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", path.stem):
            continue
        day = _parse_date(path.stem)
        if day and day < cutoff:
            path.unlink()


def publish_edition(out_dir: str | Path, edition: dict, catalog: dict, prev_state: dict | None = None) -> dict:
    """原子发布每日版次、90 天签约台账、索引、RSS 与 llms.txt。"""
    out = Path(out_dir)
    editions_dir = out / "editions"
    out.mkdir(parents=True, exist_ok=True)
    editions_dir.mkdir(parents=True, exist_ok=True)

    edition_id = str(edition.get("edition") or "")
    anchor = _parse_date(edition_id) or date.today()
    generated_at = edition.get("generated_at") or datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

    existing = _existing_signings(out, prev_state)
    from .signings import clean_edition_signings

    fresh, cleaned = clean_edition_signings(edition, existing, anchor, prev_state, WINDOW_DAYS)
    ledger_items = merge_signing_ledger(existing, cleaned, anchor)

    # latest 使用台账合并后的字段（来源更可追溯的记录可能补全品牌/房量），
    # 但保留当天故事 id，保证最新版与累计台账同 id 字段完全一致。
    from .signings import same_event

    aligned: list[dict] = []
    for row in fresh:
        match = next((item for item in ledger_items if item.get("id") == row.get("id")), None)
        if match is None:
            match = next((item for item in ledger_items if same_event(row, item)), None)
        if match is None:
            aligned.append(row)
            continue
        merged = dict(match)
        if row.get("story_id"):
            merged["story_id"] = row["story_id"]
        aligned.append(merged)
    edition["signings_today"] = aligned

    # 签约数组变了，所有派生计数必须重算，不能沿用写作阶段的旧值。
    from .destinations import build_country_stats, build_destinations
    from .validation.normalizers import recompute_summary_metrics

    recompute_summary_metrics(edition)
    macro = (edition.get("operating_factors") or {}).get("macro") if isinstance(edition.get("operating_factors"), dict) else None
    edition["destinations"] = build_destinations(edition.get("stories") or [], aligned, macro)
    highlights = edition.setdefault("map_highlights", {})
    if isinstance(highlights, dict):
        highlights["country_stats"] = build_country_stats(edition.get("stories") or [], aligned)

    write_json_atomic(out / "latest.json", edition)
    archive_path = editions_dir / f"{edition_id}.json"
    write_json_atomic(archive_path, edition)
    write_json_atomic(out / "catalog.json", catalog)

    ledger = {
        "schema_version": 1,
        "updated_at": generated_at,
        "window_days": WINDOW_DAYS,
        "total": len(ledger_items),
        "items": ledger_items,
    }
    write_json_atomic(out / "signings.json", ledger)

    index = _update_index(_existing_index(out, prev_state), edition, anchor)
    write_json_atomic(out / "index.json", index)

    feed_path = out.parent / "feed.xml"
    llms_path = out.parent / "llms.txt"
    atomic_write_text(feed_path, render_rss(edition))
    atomic_write_text(llms_path, render_llms_txt(edition, catalog))
    _prune_editions(editions_dir, anchor)

    paths = {
        "latest": out / "latest.json",
        "archive": archive_path,
        "catalog": out / "catalog.json",
        "signings": out / "signings.json",
        "index": out / "index.json",
        "feed": feed_path,
        "llms": llms_path,
    }
    return {
        "edition": edition_id,
        "signings_total": len(ledger_items),
        "editions_total": len(index.get("editions") or []),
        "paths": paths,
    }
