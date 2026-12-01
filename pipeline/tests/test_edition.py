from __future__ import annotations

import copy
import json
import re
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path

import pytest

from hradar.edition import (
    load_previous_edition,
    publish_edition,
    render_llms_txt,
    render_rss,
    write_json_atomic,
)

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "web" / "data"


@pytest.fixture
def seed_edition() -> dict:
    return json.loads((DATA / "editions" / "2026-11-30.json").read_text(encoding="utf-8"))


@pytest.fixture
def catalog() -> dict:
    return json.loads((DATA / "catalog.json").read_text(encoding="utf-8"))


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_publish_edition_writes_all_outputs_atomically(seed_edition: dict, catalog: dict, tmp_path: Path) -> None:
    out = tmp_path / "web" / "data"
    result = publish_edition(out, seed_edition, catalog)

    assert result["edition"] == seed_edition["edition"]
    for key in ("latest", "archive", "catalog", "signings", "index", "feed", "llms"):
        assert result["paths"][key].exists(), key
    assert read_json(out / "latest.json") == seed_edition
    assert read_json(out / "editions" / f"{seed_edition['edition']}.json") == seed_edition
    assert read_json(out / "catalog.json") == catalog
    assert load_previous_edition(out) == seed_edition
    assert not list(out.glob("*.tmp"))
    assert not list((out / "editions").glob("*.tmp"))


def test_render_rss_is_valid_xml_escapes_content_and_limits_20_items(seed_edition: dict) -> None:
    seed_edition["stories"][0]["title"] = "A & B <酒店> 签约"
    seed_edition["stories"][0]["summary"] = "含 & <xml> 字符"
    template = copy.deepcopy(seed_edition["stories"][0])
    while len(seed_edition["stories"]) < 25:
        row = copy.deepcopy(template)
        row["id"] = f"st-extra-{len(seed_edition['stories'])}"
        seed_edition["stories"].append(row)

    xml_text = render_rss(seed_edition, site_url="https://hotel.acity.me")
    root = ET.fromstring(xml_text)
    assert root.tag == "rss"
    assert root.attrib["version"] == "2.0"
    items = root.findall("./channel/item")
    assert len(items) == 20
    assert items[0].findtext("title") == "A & B <酒店> 签约"
    assert items[0].findtext("description") == "含 & <xml> 字符"
    pub_date = items[0].findtext("pubDate") or ""
    assert re.search(r"\d{2}:\d{2}:\d{2}", pub_date)
    assert parsedate_to_datetime(pub_date) is not None


def test_render_llms_txt_contains_key_sections(seed_edition: dict, catalog: dict) -> None:
    text = render_llms_txt(seed_edition, catalog)
    assert text.startswith("# 旅界雷达 hotel-radar")
    assert "## 今日重点故事" in text
    assert "## 今日签约与开业" in text
    assert "## 六大经营要素" in text
    assert "## 出海启示" in text
    assert "希尔顿" in text
    assert "头部集团规模参照" in text


def test_signing_ledger_merges_duplicates_and_rolls_90_days(seed_edition: dict, catalog: dict, tmp_path: Path) -> None:
    out = tmp_path / "web" / "data"
    out.mkdir(parents=True)
    anchor = date.fromisoformat(seed_edition["edition"])
    first = copy.deepcopy(seed_edition["signings_today"][0])

    same_business_different_id = copy.deepcopy(first)
    same_business_different_id["id"] = "sg-old-same-business"
    same_id = copy.deepcopy(first)
    same_id["city"] = "旧城市名"  # id 相同也应去重，新记录覆盖旧记录

    day90 = copy.deepcopy(first)
    day90["id"] = "sg-day-90"
    day90["date"] = (anchor - timedelta(days=90)).isoformat()
    day90["city"] = "九十天边界城市"
    day91 = copy.deepcopy(first)
    day91["id"] = "sg-day-91"
    day91["date"] = (anchor - timedelta(days=91)).isoformat()
    day91["city"] = "九十一天前城市"

    write_json_atomic(out / "signings.json", {
        "schema_version": 1,
        "updated_at": "2026-11-25T00:00:00Z",
        "window_days": 90,
        "total": 4,
        "items": [same_business_different_id, same_id, day90, day91],
    })

    publish_edition(out, seed_edition, catalog)
    ledger = read_json(out / "signings.json")
    items = ledger["items"]
    ids = [row["id"] for row in items]
    assert "sg-old-same-business" not in ids
    assert ids.count(first["id"]) == 1
    assert "sg-day-90" in ids
    assert "sg-day-91" not in ids
    assert ledger["total"] == len(items)
    dates = [row["date"] for row in items]
    assert dates == sorted(dates, reverse=True)


def test_index_rolling_history_preserves_recent_and_weekly(seed_edition: dict, catalog: dict, tmp_path: Path) -> None:
    out = tmp_path / "web" / "data"
    out.mkdir(parents=True)
    anchor = date.fromisoformat(seed_edition["edition"])
    recent = (anchor - timedelta(days=1)).isoformat()
    ancient = (anchor - timedelta(days=91)).isoformat()
    write_json_atomic(out / "index.json", {
        "schema_version": 1,
        "latest": recent,
        "editions": [
            {"edition": recent, "headline": "昨日", "stories_count": 9, "new_signings_count": 2, "path": f"data/editions/{recent}.json"},
            {"edition": ancient, "headline": "过旧", "stories_count": 8, "new_signings_count": 1, "path": f"data/editions/{ancient}.json"},
        ],
        "weekly": [{"week": "2026-W47", "headline": "上周回顾", "path": "data/weekly/2026-W47.json"}],
    })

    publish_edition(out, seed_edition, catalog)
    index = read_json(out / "index.json")
    editions = [row["edition"] for row in index["editions"]]
    assert editions[0] == seed_edition["edition"]
    assert recent in editions
    assert ancient not in editions
    assert index["latest"] == seed_edition["edition"]
    assert index["weekly"][0]["week"] == "2026-W47"
    current = index["editions"][0]
    assert current["path"] == f"data/editions/{seed_edition['edition']}.json"
    assert current["stories_count"] == seed_edition["summary"]["metrics"]["stories_count"]


def test_publish_prunes_edition_archives_older_than_90_days(seed_edition: dict, catalog: dict, tmp_path: Path) -> None:
    out = tmp_path / "web" / "data"
    editions_dir = out / "editions"
    editions_dir.mkdir(parents=True)
    anchor = date.fromisoformat(seed_edition["edition"])
    old = (anchor - timedelta(days=91)).isoformat()
    recent = (anchor - timedelta(days=30)).isoformat()
    write_json_atomic(editions_dir / f"{old}.json", {"edition": old})
    write_json_atomic(editions_dir / f"{recent}.json", {"edition": recent})

    publish_edition(out, seed_edition, catalog)
    assert not (editions_dir / f"{old}.json").exists()
    assert (editions_dir / f"{recent}.json").exists()
    assert (editions_dir / f"{seed_edition['edition']}.json").exists()


def test_prev_state_can_seed_signings_and_index(seed_edition: dict, catalog: dict, tmp_path: Path) -> None:
    out = tmp_path / "web" / "data"
    previous_signing = copy.deepcopy(seed_edition["signings_today"][0])
    previous_signing["id"] = "sg-prev-state"
    previous_signing["date"] = seed_edition["edition"]
    previous_signing["city"] = "上一版状态城市"
    prev_state = {
        "signings": [previous_signing],
        "index": {"schema_version": 1, "editions": [], "weekly": []},
    }
    publish_edition(out, seed_edition, catalog, prev_state=prev_state)
    ledger = read_json(out / "signings.json")
    assert "sg-prev-state" in [row["id"] for row in ledger["items"]]


def test_published_editions_have_no_undisclosed_claims_and_same_source_fx_window() -> None:
    """2026-12-01 第二轮回填的回归：历史期摘要/要点不写“未披露”，七日汇率窗口同源且标注起止。"""
    index = json.loads((DATA / "index.json").read_text(encoding="utf-8"))
    by_day = {e["edition"]: e for e in index["editions"]}
    for path in sorted((DATA / "editions").glob("????-??-??.json")):
        edition = json.loads(path.read_text(encoding="utf-8"))
        assert by_day[edition["edition"]]["headline"] == edition["summary"]["headline"], path.name
        for story in edition["stories"]:
            text = " ".join([story.get("title") or "", story.get("summary") or "", *story.get("key_facts", [])])
            assert not re.search(r"未(?:披露|公开|透露|公布)", text), (path.name, story["id"])
        for row in edition["operating_factors"]["macro"]["fx"]:
            if row.get("change_7d_pct") is None:
                continue
            start, end = date.fromisoformat(row["change_7d_from"]), date.fromisoformat(row["change_7d_to"])
            assert (end - start).days == 7 and row.get("change_7d_source"), (path.name, row["code"])
            assert end < date.fromisoformat(edition["edition"]) + timedelta(days=1), (path.name, row["code"])
