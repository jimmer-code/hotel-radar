"""每日抽样审计：另起一次模型调用，拿写稿时保存的原文快照逐条核对已发布内容。

不改数据、不阻断发布；只记录错误率并在超过阈值时让 run-remote.sh 发 ntfy 告警。
发现的错误由人写进 ``industry/corrections.json``，再 ``hradar rebuild`` 一次性修正。

两层检查：
1. 确定性：每条 ``claims[].quote`` 必须仍能在快照原文里逐字找到（防止写作阶段之后的环节改坏）；
2. 独立模型：标题、摘要逐句、要点、签约字段拆成单条陈述，判 supported / contradicted / not_found。

结果写 ``state/audit/<日期>.json``。旧格式（无 claims、无快照）的版次跳过。
"""

from __future__ import annotations

import json
import random
import re
from pathlib import Path
from typing import Any

from . import clean_text, config
from .evidence_fetch import snapshot_name
from .grounding import norm, quote_in

SAMPLE = 6
ERROR_RATE_ALERT = 0.15   # contradicted + 引文缺失 占陈述数的比例
NOT_FOUND_ALERT = 0.35    # 原文里找不到的比例（模型漏判或写作越界）
SOURCE_CAP = 6000
SIGNING_FIELDS = {"action_label": "动作", "hotel_name": "酒店", "brand": "品牌", "group_name": "集团",
                  "country_zh": "国家", "city": "城市", "rooms": "客房数", "properties_count": "项目数",
                  "expected_open": "开业时间", "partner": "合作方", "deal_model_label": "合作模式"}


def _snapshots(state_dir: Path, edition_id: str) -> dict[str, dict]:
    out = {}
    for path in (state_dir / "evidence" / edition_id).glob("*.json"):
        try:
            snap = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        out[path.stem] = snap
    return out


def pick_sample(edition: dict, n: int = SAMPLE) -> list[dict]:
    """有签约的故事全抽，其余按头版顺序取前两条，剩下按日期做种子随机抽，保证可复现。"""
    stories = [s for s in edition.get("stories") or [] if isinstance(s, dict) and s.get("claims")]
    signed = {g.get("story_id") for g in edition.get("signings_today") or []}
    first = [s for s in stories if s.get("id") in signed]
    rest = [s for s in stories if s not in first]
    picked = first + rest[:2]
    pool = [s for s in rest[2:]]
    random.Random(str(edition.get("edition"))).shuffle(pool)
    return (picked + pool)[:max(n, len(first))]


def statements(story: dict, signing: dict | None) -> list[dict]:
    rows = [{"id": "t", "text": clean_text(story.get("title"))}]
    for i, sent in enumerate(re.findall(r"[^。！？!?；;]+[。！？!?；;]?", clean_text(story.get("summary")))):
        if sent.strip():
            rows.append({"id": f"s{i + 1}", "text": sent.strip()})
    rows += [{"id": f"k{i + 1}", "text": clean_text(f)} for i, f in enumerate(story.get("key_facts") or []) if f]
    if signing:
        for key, label in SIGNING_FIELDS.items():
            value = signing.get(key)
            if value not in (None, "", "undisclosed", "未披露") and "待核实" not in str(value):
                rows.append({"id": f"g_{key}", "text": f"{story.get('title')}——{label}：{value}"})
    return rows


def _sources(story: dict, snaps: dict[str, dict]) -> list[dict]:
    urls = [c.get("url") for c in story.get("claims") or []] + [s.get("url") for s in story.get("sources") or []]
    seen, out = set(), []
    for url in urls:
        snap = snaps.get(snapshot_name(url)) if url else None
        if snap and url not in seen:
            seen.add(url)
            out.append(snap)
    return out


def _render(rows: list[dict], sources: list[dict]) -> str:
    lines = [f'<statement id="{r["id"]}">{r["text"]}</statement>' for r in rows]
    for snap in sources:
        lines.append(f'<source url="{snap.get("url")}" kind="{snap.get("kind", "full")}">')
        lines.append(str(snap.get("text") or "")[:SOURCE_CAP])
        lines.append("</source>")
    return "\n".join(lines)


def audit_story(llm: Any, prompt: str, story: dict, signing: dict | None, snaps: dict[str, dict]) -> dict:
    sources = _sources(story, snaps)
    result: dict = {"story_id": story.get("id"), "title": story.get("title"), "sources": len(sources),
                    "quote_missing": [], "verdicts": []}
    if not sources:
        result["skipped"] = "没有原文快照"
        return result
    evidence = norm("\n".join(str(s.get("text") or "") + "\n" + str(s.get("title") or "") for s in sources))
    result["quote_missing"] = [c.get("quote") for c in story.get("claims") or [] if not quote_in(c.get("quote"), evidence)]
    rows = statements(story, signing)
    data = llm.chat_json(prompt, _render(rows, sources), tag=f"audit-{story.get('id')}", prompt_version="audit-v1")
    by_id = {str(v.get("id")): v for v in data.get("verdicts") or [] if isinstance(v, dict)}
    for row in rows:
        v = by_id.get(row["id"]) or {}
        verdict = v.get("verdict") if v.get("verdict") in ("supported", "contradicted", "not_found") else "not_found"
        result["verdicts"].append({**row, "verdict": verdict, "evidence": v.get("evidence"), "note": v.get("note")})
    return result


def summarize(results: list[dict]) -> dict:
    verdicts = [v for r in results for v in r.get("verdicts") or []]
    total = len(verdicts)
    bad = sum(v["verdict"] == "contradicted" for v in verdicts) + sum(len(r.get("quote_missing") or []) for r in results)
    missing = sum(v["verdict"] == "not_found" for v in verdicts)
    rate, nf_rate = (bad / total if total else 0.0), (missing / total if total else 0.0)
    return {"statements": total, "contradicted_or_quote_missing": bad, "not_found": missing,
            "error_rate": round(rate, 3), "not_found_rate": round(nf_rate, 3),
            "alert": rate > ERROR_RATE_ALERT or nf_rate > NOT_FOUND_ALERT}


def run_audit(data_dir: str | Path, state_dir: str | Path, llm: Any, n: int = SAMPLE) -> dict:
    edition = json.loads((Path(data_dir) / "latest.json").read_text(encoding="utf-8"))
    edition_id = str(edition.get("edition"))
    snaps = _snapshots(Path(state_dir), edition_id)
    prompt = (config.PROMPTS_DIR / "audit.md").read_text(encoding="utf-8")
    signings = {g.get("story_id"): g for g in edition.get("signings_today") or []}
    results = [audit_story(llm, prompt, s, signings.get(s.get("id")), snaps) for s in pick_sample(edition, n)]
    report = {"edition": edition_id, "model": getattr(llm, "model", None), **summarize(results), "stories": results}
    out = Path(state_dir) / "audit" / f"{edition_id}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    report["path"] = str(out)
    return report


def problems(report: dict, limit: int = 8) -> list[str]:
    lines = []
    for story in report.get("stories") or []:
        for quote in story.get("quote_missing") or []:
            lines.append(f"{story['story_id']} 引文不在快照里：{str(quote)[:60]}")
        for v in story.get("verdicts") or []:
            if v["verdict"] == "contradicted":
                lines.append(f"{story['story_id']} 与原文不符：{v['text'][:50]}（{v.get('note') or ''}）")
    return lines[:limit]


__all__ = ["run_audit", "pick_sample", "statements", "summarize", "problems", "SAMPLE"]
