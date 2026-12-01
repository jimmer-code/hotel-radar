"""rebuild：更正表一处修改，所有派生文件一起重算；一致性闸门拒绝互相矛盾的数据。"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from hradar import config
from hradar.rebuild import consistency_issues, edition_issues, rebuild

DATA = config.REPO_DIR / "web" / "data"


def copy_data(tmp_path: Path) -> Path:
    out = tmp_path / "web" / "data"
    (out / "editions").mkdir(parents=True)
    for name in ("latest.json", "index.json", "signings.json", "catalog.json"):
        shutil.copy(DATA / name, out / name)
    for path in (DATA / "editions").glob("????-??-??.json"):
        shutil.copy(path, out / "editions" / path.name)
    return out


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_published_data_passes_consistency_gate() -> None:
    editions = {p.stem: load(p) for p in (DATA / "editions").glob("????-??-??.json")}
    assert consistency_issues(load(DATA / "latest.json"), editions, load(DATA / "index.json")) == []


def test_rebuild_applies_correction_everywhere(tmp_path: Path) -> None:
    out = copy_data(tmp_path)
    newest = load(out / "index.json")["latest"]
    edition = load(out / "editions" / f"{newest}.json")
    victim = edition["stories"][0]["id"]
    fixes = [{"edition": newest, "target": "story", "story_id": victim, "action": "drop", "reason": "测试：原文不支持"},
             {"edition": newest, "target": "summary", "action": "set", "set": {"headline": "更正后的标题"},
              "reason": "测试：标题引用了被删故事"}]
    result = rebuild(out, corrections=fixes)
    assert result["issues"] == [] and result["changed"] == [newest]

    latest, archived, index = load(out / "latest.json"), load(out / "editions" / f"{newest}.json"), load(out / "index.json")
    assert latest == archived
    assert victim not in {s["id"] for s in latest["stories"]}
    assert latest["summary"]["metrics"]["stories_count"] == len(edition["stories"]) - 1
    assert index["editions"][0]["headline"] == "更正后的标题"
    assert index["editions"][0]["stories_count"] == len(edition["stories"]) - 1
    assert [c["story_id"] for c in latest["corrections"] if c.get("story_id")] == [victim]
    assert "更正后的标题" in (out.parent / "llms.txt").read_text(encoding="utf-8")

    again = rebuild(out, corrections=fixes)  # 幂等：再跑一次不再变化
    assert again["changed"] == [] and len(load(out / "latest.json")["corrections"]) == 2


def test_gate_blocks_drift_and_writes_nothing(tmp_path: Path) -> None:
    out = copy_data(tmp_path)
    index = load(out / "index.json")
    index["editions"][0]["headline"] = "手改过的 index"
    (out / "index.json").write_text(json.dumps(index, ensure_ascii=False), encoding="utf-8")
    editions = {p.stem: load(p) for p in (out / "editions").glob("*.json")}
    issues = consistency_issues(load(out / "latest.json"), editions, index)
    assert [i["rule"] for i in issues] == ["index_entry"]


def test_edition_issues_fx_window_and_claim_numbers() -> None:
    edition = {"edition": "2026-12-02",
               "operating_factors": {"macro": {"fx": [
                   {"code": "THB", "change_7d_pct": -0.5, "change_7d_from": "2026-11-25", "change_7d_to": "2026-12-02",
                    "change_7d_source": "ECB"},
                   {"code": "VND", "change_7d_pct": 0.2, "change_7d_from": "2026-11-01", "change_7d_to": "2026-12-02",
                    "change_7d_source": "currency-api"},
                   {"code": "MYR", "change_7d_pct": 0.1}]}},
               "stories": [
                   {"id": "a", "title": "设282间客房", "summary": "酒店设282间客房。", "claims": [{"quote": "The 282-room property"}]},
                   {"id": "b", "title": "设300间客房", "summary": "x", "claims": [{"quote": "The 282-room property"}]},
                   {"id": "c", "title": "旧格式故事 99 间", "summary": "无 claims 字段，不追溯"}]}
    rules = [(i["rule"], i["path"]) for i in edition_issues(edition)]
    assert rules == [("fx_window", "2026-12-02:fx[VND]"), ("fx_window", "2026-12-02:fx[MYR]"),
                     ("claims_numbers", "2026-12-02:b.title")]


def test_monthly_records_need_sources_from_2026_12() -> None:
    from hradar.validation.monthly_checks import check_sources

    old = {"hotel_name": "旧记录", "highlight_month": "2026-11"}
    new = {"hotel_name": "新记录", "highlight_month": "2026-12", "source_url": "stories.hilton.com"}
    ok = {"hotel_name": "合格", "source_url": "https://stories.hilton.com/x", "last_verified": "2026-12-03"}
    issues = check_sources([old, new, ok], "watch")
    assert [i["path"] for i in issues] == ["watch[1].source_url", "watch[1].last_verified"]
    assert check_sources([old], "watch", month="2026-12")[0]["rule"] == "monthly_source_required"
