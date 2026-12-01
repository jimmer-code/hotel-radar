"""从版次归档 + 更正表重建全部派生文件，并在写入前跑一致性闸门。

为什么需要：以前修历史数据靠手改 JSON，latest / index / 台账 / feed 常常改漏一处，
导致线上各文件互相矛盾。现在所有修正只写进 ``industry/corrections.json``（签约字段
仍用 ``signing_overrides.json``），然后 ``python -m hradar rebuild`` 一次性重算：

- 每期 ``editions/<日期>.json`` 套用更正（删故事 / 改字段），并在版次里留下
  ``corrections[]`` 公开记录；随后重算计数、目的地、国家统计；
- ``latest.json`` = 最新一期归档；``index.json`` 的每行由对应归档重新生成；
- ``signings.json`` 由 ``clean_ledger`` 重算，被删故事带出的签约一并移除；
- ``feed.xml`` / ``llms.txt`` 由最新一期重新渲染。

``consistency_issues`` 是不变量闸门，``check`` 与 ``rebuild`` 共用；任何一条不满足就拒绝发布。
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

from . import config
from .grounding import numbers_supported

FX_WINDOW_DAYS = (5, 10)  # ECB 遇周末/假日取前一工作日，窗口可能略长于 7 天


# --------------------------------------------------------------- 更正表
def load_corrections(path: Any = None) -> list[dict]:
    path = Path(path) if path else config.INDUSTRY_DIR / "corrections.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    rows = payload.get("corrections") if isinstance(payload, dict) else None
    return [r for r in rows or [] if isinstance(r, dict) and r.get("edition") and r.get("reason")]


def _record(row: dict) -> dict:
    return {k: row.get(k) for k in ("target", "story_id", "action", "reason", "verified") if row.get(k) is not None}


def apply_corrections(edition: dict, corrections: list[dict]) -> list[dict]:
    """把属于本期的更正套进版次（幂等），返回本期被删故事的 story_id 列表对应的更正。"""
    day = str(edition.get("edition") or "")
    log = [c for c in edition.get("corrections") or [] if isinstance(c, dict)]
    dropped: list[dict] = []
    for row in (c for c in corrections if str(c.get("edition")) == day):
        target, action = row.get("target") or "story", row.get("action") or "set"
        if target == "story" and action == "drop":
            sid = row.get("story_id")
            edition["stories"] = [s for s in edition.get("stories") or [] if s.get("id") != sid]
            edition["signings_today"] = [s for s in edition.get("signings_today") or [] if s.get("story_id") != sid]
            dropped.append(row)
        elif target == "story" and action == "set":
            for story in edition.get("stories") or []:
                if story.get("id") == row.get("story_id"):
                    story.update(row.get("set") or {})
        elif target == "summary" and action == "set":
            edition.setdefault("summary", {}).update(row.get("set") or {})
        else:
            raise ValueError(f"未知更正类型：{target}/{action}（{day}）")
        if _record(row) not in log:
            log.append(_record(row))
    if log:
        edition["corrections"] = log
    return dropped


def _rederive(edition: dict) -> None:
    from .destinations import build_country_stats, build_destinations
    from .validation.normalizers import recompute_summary_metrics

    recompute_summary_metrics(edition)
    factors = edition.get("operating_factors")
    macro = factors.get("macro") if isinstance(factors, dict) else None
    edition["destinations"] = build_destinations(edition.get("stories") or [], edition.get("signings_today") or [], macro)
    highlights = edition.setdefault("map_highlights", {})
    if isinstance(highlights, dict):
        highlights["country_stats"] = build_country_stats(edition.get("stories") or [], edition.get("signings_today") or [])


# --------------------------------------------------------------- 不变量闸门
def _issue(rule: str, path: str, message: str) -> dict:
    return {"rule": rule, "severity": "error", "path": path, "message": message}


def edition_issues(edition: dict) -> list[dict]:
    """单期不变量：汇率窗口同源、新格式故事的数字都有引文支撑。"""
    day = str(edition.get("edition") or "?")
    out: list[dict] = []
    factors = edition.get("operating_factors") if isinstance(edition.get("operating_factors"), dict) else {}
    for row in ((factors.get("macro") or {}).get("fx") or []):
        if not isinstance(row, dict) or row.get("change_7d_pct") is None:
            continue
        try:
            span = (date.fromisoformat(row["change_7d_to"]) - date.fromisoformat(row["change_7d_from"])).days
        except (KeyError, TypeError, ValueError):
            span = None
        if not row.get("change_7d_source") or span is None or not FX_WINDOW_DAYS[0] <= span <= FX_WINDOW_DAYS[1]:
            out.append(_issue("fx_window", f"{day}:fx[{row.get('code')}]",
                              f"7 日涨跌缺同源窗口或窗口 {span} 天不在 {FX_WINDOW_DAYS}"))
    for story in edition.get("stories") or []:
        if not isinstance(story, dict) or "claims" not in story:
            continue  # 2026-12 之前的旧格式故事没有引文，不追溯
        quotes = [c.get("quote") for c in story.get("claims") or [] if isinstance(c, dict) and c.get("quote")]
        if not quotes:
            out.append(_issue("claims_missing", f"{day}:{story.get('id')}", "新格式故事没有任何引文"))
            continue
        for field in ("title", "summary"):
            if not numbers_supported(story.get(field), quotes):
                out.append(_issue("claims_numbers", f"{day}:{story.get('id')}.{field}",
                                  f"数字没有引文支撑：{str(story.get(field))[:60]}"))
    return out


def consistency_issues(latest: dict, editions: dict[str, dict], index: dict) -> list[dict]:
    """跨文件不变量：latest = 最新一期归档；index 每行与归档一致且一一对应。"""
    from .edition import _index_entry

    out: list[dict] = []
    if not editions:
        return [_issue("editions_missing", "editions", "没有任何版次归档")]
    newest = max(editions)
    if latest != editions[newest]:
        out.append(_issue("latest_mismatch", "latest.json", f"latest.json 与 editions/{newest}.json 内容不一致"))
    if str(index.get("latest") or "") != newest:
        out.append(_issue("index_latest", "index.latest", f"index.latest={index.get('latest')}，应为 {newest}"))
    rows = {str(r.get("edition")): r for r in index.get("editions") or [] if isinstance(r, dict)}
    for day in sorted(set(rows) ^ set(editions)):
        out.append(_issue("index_coverage", f"index.editions[{day}]", "index 与 editions/ 目录不是一一对应"))
    for day in sorted(set(rows) & set(editions)):
        want = _index_entry(editions[day])
        diff = [k for k, v in want.items() if rows[day].get(k) != v]
        if diff:
            out.append(_issue("index_entry", f"index.editions[{day}]", f"与归档不一致的字段：{', '.join(diff)}"))
    for day in sorted(editions):
        out.extend(edition_issues(editions[day]))
    return out


# --------------------------------------------------------------- 重建
def _load(path: Path) -> dict:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return payload if isinstance(payload, dict) else {}


def rebuild(data_dir: str | Path, *, corrections: list[dict] | None = None, write: bool = True) -> dict:
    """重算全部派生文件；闸门有错误时不写任何文件。返回 {issues, changed, dropped_signings}。"""
    from .edition import WINDOW_DAYS, _index_entry, atomic_write_text, render_llms_txt, render_rss, write_json_atomic
    from .signings import clean_ledger, load_overrides

    out = Path(data_dir)
    corrections = load_corrections() if corrections is None else corrections
    paths = {p.stem: p for p in sorted((out / "editions").glob("????-??-??.json"))}
    before = {day: _load(p) for day, p in paths.items()}
    editions = json.loads(json.dumps(before))
    removed: set[tuple[str, str]] = set()
    for day, edition in editions.items():
        for row in apply_corrections(edition, corrections):
            removed.add((day.replace("-", ""), str(row.get("story_id"))))
        _rederive(edition)
    if not editions:
        return {"issues": [_issue("editions_missing", "editions", "没有任何版次归档")], "changed": []}
    newest = max(editions)

    ledger = _load(out / "signings.json")
    items = [r for r in ledger.get("items") or [] if isinstance(r, dict)
             and (str(r.get("id") or "")[3:11], str(r.get("story_id"))) not in removed]
    kept, _rejected = clean_ledger(items, anchor=date.fromisoformat(newest), window_days=WINDOW_DAYS,
                                   overrides=load_overrides())
    ledger = {**ledger, "schema_version": ledger.get("schema_version", 1), "window_days": WINDOW_DAYS,
              "total": len(kept), "items": kept}

    index = _load(out / "index.json")
    index.update(schema_version=max(int(index.get("schema_version") or 0), 2), latest=newest,
                 editions=[_index_entry(editions[d]) for d in sorted(editions, reverse=True)])
    index.setdefault("weekly", [])
    latest = editions[newest]

    issues = consistency_issues(latest, editions, index)
    changed = [d for d in editions if editions[d] != before[d]]
    if issues or not write:
        return {"issues": issues, "changed": changed, "ledger_total": len(kept)}
    for day in changed:
        write_json_atomic(paths[day], editions[day])
    write_json_atomic(out / "latest.json", latest)
    write_json_atomic(out / "index.json", index)
    write_json_atomic(out / "signings.json", ledger)
    catalog = _load(out / "catalog.json") or None
    atomic_write_text(out.parent / "feed.xml", render_rss(latest))
    atomic_write_text(out.parent / "llms.txt", render_llms_txt(latest, catalog))
    return {"issues": [], "changed": changed, "ledger_total": len(kept)}


__all__ = ["load_corrections", "apply_corrections", "edition_issues", "consistency_issues", "rebuild"]
