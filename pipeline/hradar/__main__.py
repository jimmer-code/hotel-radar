"""旅界雷达命令行：`python -m hradar run` / `python -m hradar check`。"""

from __future__ import annotations

import argparse
import json
import sys
import time
import traceback
from pathlib import Path
from typing import Any, Mapping

from . import config


def _log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def _status(name: str, started: float) -> None:
    _log(f"  ✓ {name}（{time.perf_counter() - started:.1f}s）")


def _load_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError) as exc:
        _log(f"  ! 读取 {path} 失败：{exc}")
        return {}


def _issue_level(issue: Any) -> str:
    if isinstance(issue, Mapping):
        return str(issue.get("severity") or issue.get("level") or issue.get("kind") or "warning").lower()
    return "warning"


def _issue_text(issue: Any) -> str:
    if isinstance(issue, Mapping):
        code = issue.get("code") or issue.get("rule") or issue.get("id") or ""
        message = issue.get("message") or issue.get("detail") or issue.get("msg") or str(issue)
        path = issue.get("path") or issue.get("field") or ""
        return f"[{code}] {path} {message}".strip()
    return str(issue)


def _print_issues(issues: Any, limit: int = 40) -> int:
    rows = issues if isinstance(issues, (list, tuple)) else []
    counts: dict[str, int] = {}
    for issue in rows:
        counts[_issue_level(issue)] = counts.get(_issue_level(issue), 0) + 1
    for issue in rows[:limit]:
        _log(f"  - {_issue_level(issue)}: {_issue_text(issue)}")
    if len(rows) > limit:
        _log(f"  … 另有 {len(rows) - limit} 条问题未展开")
    if counts:
        _log("  校验问题统计：" + "，".join(f"{level} {count}" for level, count in sorted(counts.items())))
    errors = sum(count for level, count in counts.items() if level in ("error", "fatal", "critical"))
    return errors


def _make_llm(args: argparse.Namespace) -> Any:
    from .llm import LLMClient

    if getattr(args, "no_llm", False):
        _log("  ⚠ --no-llm：全部使用确定性规则，不消耗 token")
        return LLMClient(dry_run=True, cache=False)
    client = LLMClient()
    if client.offline:
        _log("  ⚠ 未检测到 API key，自动进入确定性离线回退（可加 --offline-fallback 明确此意图）")
    return client


def cmd_run(args: argparse.Namespace) -> int:
    from .catalog import build_catalog
    from .cluster import build_clusters
    from .edition import load_previous_edition, publish_edition
    from .fetch import fetch_all_sources
    from .industry import load_sources, load_taxonomy
    from .macro import fetch_macro
    from .pipeline_stages.score import score_clusters
    from .pipeline_stages.synthesize import synthesize_edition
    from .pipeline_stages.write import write_stories
    from .validation.gate import validate_and_repair

    started = time.perf_counter()
    edition_date = config.edition_date_today()
    out_dir = Path(args.out)
    _log(f"旅界雷达 {edition_date} 开始（窗口 {args.hours}h）")

    step = time.perf_counter()
    sources = load_sources()
    taxonomy = load_taxonomy()
    _log(f"  → 已加载 {len(sources) if hasattr(sources, '__len__') else '?'} 个来源与行业底库")
    _status("配置加载", step)

    step = time.perf_counter()
    items, health = fetch_all_sources(sources=sources, window_hours=int(args.hours))
    _status(f"抓取 {len(items)} 条", step)

    step = time.perf_counter()
    clusters, memory = build_clusters(
        items, taxonomy=taxonomy, edition_date=edition_date, health=health,
        state_dir=args.state_dir,
    )
    _status(f"聚成 {len(clusters)} 个故事簇（事件库 {memory.get('events_total', 0)} 条）", step)

    llm = _make_llm(args)

    step = time.perf_counter()
    scored = score_clusters(clusters, llm=llm, taxonomy=taxonomy, edition_date=edition_date)
    _status(f"打分选出 {len(scored)} 条候选", step)

    step = time.perf_counter()
    stories, signings = write_stories(
        scored, llm=llm, taxonomy=taxonomy, edition_date=edition_date, now_iso=config.utc_now_iso()
    )
    _status(f"成稿 {len(stories)} 张故事卡，签约 {len(signings)} 条", step)

    step = time.perf_counter()
    macro = fetch_macro()
    _status("宏观与汇率", step)

    step = time.perf_counter()
    edition = synthesize_edition(
        stories, signings, llm=llm, taxonomy=taxonomy, edition_date=edition_date,
        generated_at=config.utc_now_iso(), source_health=health, window_hours=int(args.hours), macro=macro,
    )
    _status("合成版次", step)

    step = time.perf_counter()
    edition, issues = validate_and_repair(edition, raw_evidence_pool=items, taxonomy=taxonomy)
    _status("契约校验与防幻觉闸门", step)
    if issues:
        _print_issues(issues)
    else:
        _log("  校验通过，无问题")

    step = time.perf_counter()
    catalog = build_catalog()
    previous = load_previous_edition(out_dir)
    result = publish_edition(out_dir, edition, catalog, prev_state=previous)
    _status(f"发布到 {out_dir}", step)

    stats = getattr(llm, "stats", {})
    _log(
        "完成："
        f"stories={len(stories)} signings={len(signings)} "
        f"llm calls={stats.get('calls', 0)} cache={stats.get('cache_hits', 0)} "
        f"offline={stats.get('offline', 0)} failures={stats.get('failures', 0)} "
        f"总耗时 {time.perf_counter() - started:.1f}s"
    )
    if isinstance(result, Mapping) and result:
        _log(f"发布结果：{json.dumps(result, ensure_ascii=False, default=str)[:500]}")
    return 0


def cmd_monthly(args: argparse.Namespace) -> int:
    from .catalog import build_catalog
    from .monthly import build_monthly_report, publish_monthly_report

    started = time.perf_counter()
    out_dir = Path(args.out)
    _log(f"旅界雷达月度投研 {args.month} 开始")
    report, issues = build_monthly_report(
        args.month, out_dir, no_llm=bool(args.no_llm), offline=bool(args.offline_fallback)
    )
    errors = _print_issues(issues) if issues else 0
    if issues:
        _log("  月报校验存在上述问题")
    else:
        _log("  月报校验通过，无问题")
    if errors:
        _log(f"✗ 月报校验未通过：{errors} 个错误，未发布")
        return 1
    try:
        catalog = build_catalog()
    except Exception as exc:  # noqa: BLE001 - catalog 慢变量失败不应阻断月报
        _log(f"  ⚠ catalog 生成失败，本次不更新 catalog.json：{exc}")
        catalog = None
    result = publish_monthly_report(out_dir, report, catalog=catalog)
    _log(
        "完成："
        f"month={result['month']} watchlist={result['watchlist_total']} "
        f"transactions={result['transactions_total']} 总耗时 {time.perf_counter() - started:.1f}s"
    )
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    from .industry import load_taxonomy
    from .validation.gate import validate_and_repair, validate_catalog

    data_dir = Path(args.data)
    latest = _load_json(data_dir / "latest.json")
    catalog = _load_json(data_dir / "catalog.json")
    if not latest:
        _log(f"✗ {data_dir / 'latest.json'} 不存在或不是 JSON 对象")
        return 1
    taxonomy = load_taxonomy()
    cleaned, issues = validate_and_repair(latest, raw_evidence_pool=None, taxonomy=taxonomy)
    issues = list(issues or []) + list(validate_catalog(catalog) or [])
    issues.extend(_normalization_diff(latest, cleaned))
    issues.extend(_latest_signing_issues(latest, _load_json(data_dir / "signings.json")))
    issues.extend(_ledger_issues(_load_json(data_dir / "signings.json")))

    from .validation.monthly_rules import REQUIRED_SECTIONS, validate_monthly_report

    monthly_dir = data_dir / "monthly"
    if monthly_dir.is_dir():
        for path in sorted(monthly_dir.glob("*.json")):
            payload = _load_json(path)
            if not payload:
                issues.append({"rule": "monthly_json", "severity": "error", "path": str(path), "message": "月报文件缺失或不是 JSON 对象"})
                continue
            _cleaned, monthly_issues = validate_monthly_report(payload)
            for issue in monthly_issues:
                row = dict(issue)
                row["path"] = f"monthly/{path.name}:{row.get('path', '$')}"
                issues.append(row)

    ledger_files = [data_dir / "watchlist.json", data_dir / "transactions.json"]
    existing_ledgers = [path for path in ledger_files if path.exists()]
    if existing_ledgers:
        watchlist_payload = _load_json(data_dir / "watchlist.json")
        transactions_payload = _load_json(data_dir / "transactions.json")
        probe = {"month": "2000-01", **{section: {} for section in REQUIRED_SECTIONS}}
        probe["demand_performance"] = {"methodology_disclaimer": "ledger check"}
        probe["investment_property"] = {
            "disclaimer": "ledger check",
            "transactions": transactions_payload.get("items") if isinstance(transactions_payload, dict) else [],
        }
        probe["supply_pipeline"] = {
            "watchlist_items": watchlist_payload.get("items") if isinstance(watchlist_payload, dict) else []
        }
        _cleaned, ledger_issues = validate_monthly_report(probe)
        for issue in ledger_issues:
            row = dict(issue)
            row["path"] = f"watchlist/transactions:{row.get('path', '$')}"
            issues.append(row)

    issues.extend(_ledger_issues(_load_json(data_dir / "signings.json")))
    errors = _print_issues(issues)
    if errors:
        _log(f"✗ 校验未通过：{errors} 个错误")
        return 1
    _log(f"✓ 校验通过：{data_dir}（stories={len(latest.get('stories') or [])}）")
    return 0


def _normalization_diff(live: dict, cleaned: dict) -> list[dict]:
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


def _latest_signing_issues(latest: dict, ledger: dict | None) -> list[dict]:
    """当日签约必须符合台账规则、与累计台账一致，并驱动派生统计。"""
    from .destinations import build_country_stats, build_destinations
    from .signings import dedupe_events, ledger_rejection, same_event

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


def _ledger_issues(ledger: dict) -> list[dict]:
    """签约台账：收录范围、同事件重复、total 与明细一致。"""
    from .signings import dedupe_events, ledger_rejection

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


def cmd_ledger(args: argparse.Namespace) -> int:
    """按收录范围、事件指纹与人工更正重建 signings.json（不联网、不调 LLM）。"""
    from datetime import date

    from .edition import WINDOW_DAYS, write_json_atomic
    from .signings import clean_ledger, load_overrides

    path = Path(args.data) / "signings.json"
    ledger = _load_json(path)
    items = [row for row in ledger.get("items") or [] if isinstance(row, dict)]
    anchor = date.fromisoformat(args.anchor) if args.anchor else None
    kept, rejected = clean_ledger(items, anchor=anchor, window_days=WINDOW_DAYS, overrides=load_overrides())
    for row in rejected:
        _log(f"  剔除 {row.get('id')}：{row.get('_reject_reason')}")
    for row in kept:
        if row.get("merged_ids"):
            _log(f"  合并 {row.get('id')} ← {', '.join(row['merged_ids'])}")
    _log(f"台账 {len(items)} 条 → 收录 {len(kept)} 条（剔除 {len(rejected)} 条）")
    if args.dry_run:
        return 0
    write_json_atomic(path, {**ledger, "schema_version": ledger.get("schema_version", 1),
                             "window_days": WINDOW_DAYS, "total": len(kept), "items": kept})
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m hradar", description="旅界雷达每日情报流水线")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="跑一轮完整流水线并发布静态数据")
    run.add_argument("--out", default=str(config.REPO_DIR / "web" / "data"), help="输出目录")
    run.add_argument("--hours", type=int, default=int(config.NEWS_HOURS), help="新闻窗口小时数")
    run.add_argument("--no-llm", action="store_true", help="完全不用 LLM，走确定性规则")
    run.add_argument("--offline-fallback", action="store_true",
                     help="无 API key 时明确使用确定性回退（用于冒烟测试，不消耗 token）")
    run.add_argument("--state-dir", default=None, help="14 天事件记忆目录，默认 state/")
    run.set_defaults(func=cmd_run)

    monthly = sub.add_parser("monthly", help="构建并发布锦江东南亚月度投研报告")
    monthly.add_argument("--month", required=True, help="月份，格式 YYYY-MM，例如 2026-11")
    monthly.add_argument("--out", default=str(config.REPO_DIR / "web" / "data"), help="输出目录")
    monthly.add_argument("--no-llm", action="store_true", help="完全不用 LLM，走确定性规则")
    monthly.add_argument("--offline-fallback", action="store_true",
                         help="不访问宏观/官方统计网络源，使用种子与既有台账兜底")
    monthly.set_defaults(func=cmd_monthly)

    check = sub.add_parser("check", help="校验已有 latest.json、catalog.json 与月度投研数据")
    check.add_argument("--data", default=str(config.REPO_DIR / "web" / "data"), help="数据目录")
    check.set_defaults(func=cmd_check)

    ledger = sub.add_parser("ledger", help="按收录范围与事件去重重建签约台账 signings.json")
    ledger.add_argument("--data", default=str(config.REPO_DIR / "web" / "data"), help="数据目录")
    ledger.add_argument("--anchor", default=None, help="90 天窗口锚点日期 YYYY-MM-DD，默认不裁剪")
    ledger.add_argument("--dry-run", action="store_true", help="只打印剔除与合并结果，不写文件")
    ledger.set_defaults(func=cmd_ledger)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return int(args.func(args))
    except KeyboardInterrupt:
        _log("已中断")
        return 130
    except Exception:
        _log("流水线异常：")
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
