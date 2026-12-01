"""已发布数据文件的校验（``python -m hradar check`` 使用）：闸门静默修复、latest 与台账、台账自身。"""

from __future__ import annotations


def normalization_diff(live: dict, cleaned: dict) -> list[dict]:
    """把“合规修复”显式报出来：坏数据不能因为闸门静默修过就算通过。"""
    out: list[dict] = []
    live_stories = [s for s in live.get("stories") or [] if isinstance(s, dict)]
    clean_stories = [s for s in cleaned.get("stories") or [] if isinstance(s, dict)]
    if len(live_stories) != len(clean_stories):
        out.append({"rule": "normalization_story_count", "severity": "error", "path": "stories",
                    "message": f"闸门会移除重复/无效故事：{len(live_stories)} → {len(clean_stories)}"})
    for before, after in zip(live_stories, clean_stories):
        if before.get("evidence_level") != after.get("evidence_level"):
            out.append({"rule": "normalization_evidence", "severity": "error",
                        "path": f"stories[{before.get('id')}].evidence_level",
                        "message": f"线上 {before.get('evidence_level')}；按聚合器规则应为 {after.get('evidence_level')}"})
    live_metrics = (live.get("summary") or {}).get("metrics") or {}
    clean_metrics = (cleaned.get("summary") or {}).get("metrics") or {}
    for key, value in clean_metrics.items():
        if live_metrics.get(key) != value:
            out.append({"rule": "normalization_metrics", "severity": "error", "path": f"summary.metrics.{key}",
                        "message": f"线上 {live_metrics.get(key)}；按数组重算应为 {value}"})
    return out


def latest_signing_issues(latest: dict, ledger: dict | None) -> list[dict]:
    """当日签约必须符合台账规则、与累计台账一致，并驱动派生统计。"""
    from ..destinations import build_country_stats, build_destinations
    from ..signings import dedupe_events, ledger_rejection, same_event

    items = [row for row in latest.get("signings_today") or [] if isinstance(row, dict)]
    out: list[dict] = []
    for idx, row in enumerate(items):
        reason = ledger_rejection(row)
        if reason:
            out.append({"rule": "latest_signing_scope", "severity": "error",
                        "path": f"signings_today[{idx}]",
                        "message": f"{row.get('id')}：{reason}"})
    if len(dedupe_events(items)) != len(items):
        out.append({"rule": "latest_signing_duplicates", "severity": "error", "path": "signings_today",
                    "message": f"当日签约含同一事件重复：{len(items)} 条只对应 {len(dedupe_events(items))} 个事件"})
    metrics = (latest.get("summary") or {}).get("metrics") or {}
    if metrics.get("new_signings_count") != len(items):
        out.append({"rule": "latest_signing_count", "severity": "error", "path": "summary.metrics.new_signings_count",
                    "message": f"new_signings_count={metrics.get('new_signings_count')}，signings_today={len(items)}"})

    ledger_items = [row for row in (ledger or {}).get("items") or [] if isinstance(row, dict)]
    by_id = {str(row.get("id")): row for row in ledger_items}
    fields = ("group_id", "group_name", "brand", "tier", "action", "deal_model", "country_iso", "rooms")
    for row in items:
        if ledger_rejection(row):
            continue
        old = by_id.get(str(row.get("id")))
        if old is None:
            match = next((x for x in ledger_items if same_event(row, x)), None)
            if match is not None:
                out.append({"rule": "latest_signing_ledger_id", "severity": "error",
                            "path": f"signings_today[{row.get('id')}]",
                            "message": f"与台账 {match.get('id')} 是同一事件但 id 不同"})
            else:
                out.append({"rule": "latest_signing_ledger_missing", "severity": "error",
                            "path": f"signings_today[{row.get('id')}]",
                            "message": "当日签约不在累计台账中"})
            continue
        for field in fields:
            if old.get(field) != row.get(field):
                out.append({"rule": "latest_signing_ledger_mismatch", "severity": "error",
                            "path": f"signings_today[{row.get('id')}].{field}",
                            "message": f"latest={row.get(field)!r}；台账={old.get(field)!r}"})

    macro = ((latest.get("operating_factors") or {}).get("macro")) if isinstance(latest.get("operating_factors"), dict) else None
    expected_dest = build_destinations(latest.get("stories") or [], items, macro)
    if latest.get("destinations") != expected_dest:
        out.append({"rule": "latest_destinations_stale", "severity": "error", "path": "destinations",
                    "message": "destinations 与 stories/signings 重算结果不一致"})
    highlights = latest.get("map_highlights") if isinstance(latest.get("map_highlights"), dict) else {}
    expected_stats = build_country_stats(latest.get("stories") or [], items)
    if highlights.get("country_stats") != expected_stats:
        out.append({"rule": "latest_country_stats_stale", "severity": "error", "path": "map_highlights.country_stats",
                    "message": "country_stats 与 stories/signings 重算结果不一致"})
    return out


def ledger_issues(ledger: dict) -> list[dict]:
    """签约台账：收录范围、同事件重复、total 与明细一致。"""
    from ..signings import dedupe_events, ledger_rejection

    items = [row for row in ledger.get("items") or [] if isinstance(row, dict)] if ledger else []
    issues = [{"rule": "signing_ledger_scope", "severity": "error", "path": f"signings.items[{idx}]",
               "message": f"{row.get('id')}：{reason}"}
              for idx, row in enumerate(items) if (reason := ledger_rejection(row))]
    if len(dedupe_events(items)) != len(items):
        issues.append({"rule": "signing_ledger_duplicates", "severity": "error", "path": "signings.items",
                       "message": f"台账含同一事件的重复记录：{len(items)} 条只对应 {len(dedupe_events(items))} 个事件"})
    if ledger and ledger.get("total") != len(items):
        issues.append({"rule": "signing_ledger_total", "severity": "error", "path": "signings.total",
                       "message": f"total={ledger.get('total')} 与明细 {len(items)} 条不一致"})
    return issues


__all__ = ["normalization_diff", "latest_signing_issues", "ledger_issues"]
