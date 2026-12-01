from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from hradar.validation import compute_metrics, scrub_banlist, validate_and_repair, validate_catalog
from hradar.validation.rules import run_rules

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "web" / "data"


@pytest.fixture
def seed_edition() -> dict:
    edition = json.loads((DATA / "latest.json").read_text(encoding="utf-8"))
    if not edition.get("signings_today"):
        story = edition["stories"][0]
        edition["signings_today"] = [{
            "id": "sg-seed-1", "date": edition["edition"], "story_id": story["id"],
            "group_id": "marriott", "group_name": "万豪国际", "group_camp": "global",
            "brand": "Tribute Portfolio", "tier": "upper_upscale", "tier_label": "高端",
            "action": "opening", "action_label": "新开业", "deal_model": "conversion", "deal_model_label": "翻牌改造", "country_iso": "MYS",
            "country_zh": "马来西亚", "city": "槟城", "lat": 5.4141, "lng": 100.3288,
            "iata_code": "PEN", "rooms": 282, "rooms_text": "282间", "properties_count": 1,
            "summary": "测试签约", "source_name": "Test", "source_url": "https://example.com/x",
        }]
        edition["summary"].setdefault("metrics", {})["new_signings_count"] = 1
    return edition


def by_rule(issues: list[dict], rule: str) -> list[dict]:
    return [issue for issue in issues if issue.get("rule") == rule]


def with_signing(edition: dict) -> dict:
    """部分版次当日无新签约；规则单测需要一个可引用的合成签约。"""
    if edition.get("signings_today"):
        return edition
    story = edition["stories"][0]
    edition["signings_today"] = [{
        "id": "sg-test-1", "date": edition["edition"], "story_id": story["id"],
        "group_id": "marriott", "group_name": "万豪国际", "group_camp": "global",
        "brand": "Tribute Portfolio", "tier": "upper_upscale", "tier_label": "高端",
        "action": "opening", "action_label": "新开业", "deal_model": "conversion", "deal_model_label": "翻牌改造", "country_iso": "MYS",
        "country_zh": "马来西亚", "city": "槟城", "lat": 5.4141, "lng": 100.3288,
        "iata_code": "PEN", "rooms": 282, "rooms_text": "282间", "properties_count": 1,
        "summary": "测试签约", "source_name": "Test", "source_url": "https://example.com/x",
    }]
    edition["summary"].setdefault("metrics", {})["new_signings_count"] = 1
    return edition


def test_real_seed_latest_validates_clean_after_repair(seed_edition: dict) -> None:
    original = copy.deepcopy(seed_edition)
    cleaned, issues = validate_and_repair(seed_edition)
    assert issues == []
    assert seed_edition == original  # gate 不修改调用方对象
    assert cleaned["summary"]["metrics"]["stories_count"] == len(cleaned["stories"])
    assert cleaned["summary"]["metrics"]["new_signings_count"] == len(cleaned["signings_today"])


def test_real_catalog_validates_clean() -> None:
    catalog = json.loads((DATA / "catalog.json").read_text(encoding="utf-8"))
    assert validate_catalog(catalog) == []


def test_banlist_scrubbing_preserves_readable_sentences(seed_edition: dict) -> None:
    seed_edition["stories"][0]["title"] = "重磅！希尔顿史诗级签约震撼来袭"
    seed_edition["stories"][0]["summary"] = "这一炸裂消息引爆市场，引发广泛关注。"
    seed_edition["outbound_insights"][0]["thesis"] = "值得注意的是，这将颠覆行业。"
    cleaned, issues = validate_and_repair(seed_edition)
    assert "重磅" not in cleaned["stories"][0]["title"]
    assert "史诗级" not in cleaned["stories"][0]["title"]
    assert "震撼来袭" not in cleaned["stories"][0]["title"]
    assert "引发广泛关注" not in cleaned["stories"][0]["summary"]
    assert "值得注意的是" not in cleaned["outbound_insights"][0]["thesis"]
    assert by_rule(issues, "no_banlist_wording") == []
    assert scrub_banlist("重磅推出新项目") == "推出新项目"


def test_deduplicate_stories_by_id_and_event_key_and_remap_references(seed_edition: dict) -> None:
    original_count = len(seed_edition["stories"])
    first = copy.deepcopy(seed_edition["stories"][0])
    same_event = copy.deepcopy(first)
    same_event["id"] = "st-duplicate-event"
    same_id = copy.deepcopy(first)
    seed_edition["stories"].insert(1, same_event)
    seed_edition["stories"].insert(2, same_id)
    seed_edition["signings_today"][0]["story_id"] = "st-duplicate-event"

    cleaned, issues = validate_and_repair(seed_edition)
    assert len(cleaned["stories"]) == original_count
    assert cleaned["signings_today"][0]["story_id"] == first["id"]
    assert by_rule(issues, "unique_story_ids") == []


def test_clamp_story_scores_to_0_100(seed_edition: dict) -> None:
    story = seed_edition["stories"][0]
    story["importance"] = 120
    story["heat"] = -5
    story["sea_relevance"] = 105.5
    cleaned, _ = validate_and_repair(seed_edition)
    assert cleaned["stories"][0]["importance"] == 100
    assert cleaned["stories"][0]["heat"] == 0
    assert cleaned["stories"][0]["sea_relevance"] == 100


def test_missing_rooms_are_normalized_to_undisclosed(seed_edition: dict) -> None:
    signing = seed_edition["signings_today"][0]
    signing.pop("rooms")
    signing.pop("rooms_text")
    cleaned, _ = validate_and_repair(seed_edition)
    assert cleaned["signings_today"][0]["rooms"] is None
    assert cleaned["signings_today"][0]["rooms_text"] == "房量待核实"  # 抽取不到不等于公开未披露


def test_story_sources_sorted_by_authority_tier(seed_edition: dict) -> None:
    sources = seed_edition["stories"][0]["sources"]
    base = copy.deepcopy(sources[0])
    sources[:] = [
        dict(base, tier="T3", name="低权威"),
        dict(base, tier="T1", name="高权威"),
        dict(base, tier="T2", name="中权威"),
    ]
    cleaned, _ = validate_and_repair(seed_edition)
    assert [s["tier"] for s in cleaned["stories"][0]["sources"]] == ["T1", "T2", "T3"]


def test_metrics_are_recomputed_deterministically(seed_edition: dict) -> None:
    seed_edition["summary"]["metrics"].update({
        "stories_count": 999,
        "sea_stories_count": 0,
        "new_signings_count": 0,
        "operating_signals_count": 0,
    })
    cleaned, issues = validate_and_repair(seed_edition)
    expected = compute_metrics(cleaned)
    assert cleaned["summary"]["metrics"]["stories_count"] == expected["stories_count"] == len(cleaned["stories"])
    assert cleaned["summary"]["metrics"]["sea_stories_count"] == expected["sea_stories_count"]
    assert cleaned["summary"]["metrics"]["new_signings_count"] == expected["new_signings_count"] == len(cleaned["signings_today"])
    assert cleaned["summary"]["metrics"]["operating_signals_count"] == expected["operating_signals_count"]
    assert expected["stories_count"] >= 10 and expected["new_signings_count"] >= 1 and expected["operating_signals_count"] >= 3
    assert by_rule(issues, "metrics_match_arrays") == []


def test_invalid_insight_anchors_are_dropped_and_all_invalid_still_flags(seed_edition: dict) -> None:
    insight = seed_edition["outbound_insights"][0]
    valid = insight["anchored_story_ids"][0]
    insight["anchored_story_ids"] = [valid, "st-not-exists"]
    cleaned, issues = validate_and_repair(seed_edition)
    assert cleaned["outbound_insights"][0]["anchored_story_ids"] == [valid]
    assert by_rule(issues, "insight_anchors_valid") == []

    seed_edition["outbound_insights"][0]["anchored_story_ids"] = ["st-not-exists"]
    cleaned, issues = validate_and_repair(seed_edition)
    assert cleaned["outbound_insights"][0]["anchored_story_ids"] == []
    assert by_rule(issues, "insight_anchors_valid")


def test_schema_required_flags_bad_enum_and_missing_required_field(seed_edition: dict) -> None:
    seed_edition["stories"][0]["category"] = "breaking_news"
    del seed_edition["signings_today"][0]["group_camp"]
    issues = run_rules(seed_edition)
    schema_issues = by_rule(issues, "schema_required")
    assert any("category" in issue["path"] for issue in schema_issues)
    assert any("group_camp" in issue["path"] for issue in schema_issues)


def test_unique_story_and_signing_ids_rule(seed_edition: dict) -> None:
    with_signing(seed_edition)
    seed_edition["stories"].append(copy.deepcopy(seed_edition["stories"][0]))
    seed_edition["signings_today"].append(copy.deepcopy(seed_edition["signings_today"][0]))
    issues = by_rule(run_rules(seed_edition), "unique_story_ids")
    assert len(issues) >= 2
    assert any("stories" in issue["path"] for issue in issues)
    assert any("signings_today" in issue["path"] for issue in issues)


def test_valid_coordinates_rule_checks_story_signing_and_corridor(seed_edition: dict) -> None:
    with_signing(seed_edition)
    seed_edition["stories"][0]["lat"] = 91
    seed_edition["signings_today"][0]["lng"] = -181
    seed_edition["map_highlights"]["corridors"][0]["to_lat"] = "north"
    issues = by_rule(run_rules(seed_edition), "valid_coordinates")
    paths = {issue["path"] for issue in issues}
    assert "stories[0].lat" in paths
    assert "signings_today[0].lng" in paths
    assert "map_highlights.corridors[0].to_lat" in paths


def test_story_has_source_rule_requires_valid_http_url(seed_edition: dict) -> None:
    seed_edition["stories"][0]["sources"] = [{"name": "坏来源", "url": "not-a-url"}]
    issues = by_rule(run_rules(seed_edition), "story_has_source")
    assert len(issues) == 1
    assert issues[0]["path"] == "stories[0].sources"


def test_signing_story_link_rule(seed_edition: dict) -> None:
    with_signing(seed_edition)
    seed_edition["signings_today"][0]["story_id"] = "st-missing"
    issues = by_rule(run_rules(seed_edition), "signing_story_link")
    assert len(issues) == 1
    assert "st-missing" in issues[0]["message"]


def test_insight_anchors_valid_rule_reports_broken_references(seed_edition: dict) -> None:
    seed_edition["outbound_insights"][0]["anchored_story_ids"] = ["st-missing"]
    issues = by_rule(run_rules(seed_edition), "insight_anchors_valid")
    assert len(issues) >= 1
    assert any("st-missing" in issue["message"] for issue in issues)


def test_six_operating_factors_rule_reports_missing_key(seed_edition: dict) -> None:
    factors = seed_edition["operating_factors"]["factors"]
    seed_edition["operating_factors"]["factors"] = [f for f in factors if f["key"] != "aviation"]
    issues = by_rule(run_rules(seed_edition), "six_operating_factors")
    assert len(issues) == 1
    assert "aviation" in issues[0]["message"]


def test_no_banlist_wording_rule_reports_unscrubbed_text(seed_edition: dict) -> None:
    seed_edition["stories"][0]["title"] = "重磅签约震撼来袭"
    issues = by_rule(run_rules(seed_edition), "no_banlist_wording")
    assert len(issues) == 1
    assert issues[0]["path"] == "stories[0].title"


def numeric_evidence_pool(seed_edition: dict) -> list[dict]:
    return [
        {"story_id": row.get("story_id"), "text": f"{row.get('rooms')} rooms"}
        for row in seed_edition.get("signings_today") or []
        if row.get("rooms") and row.get("story_id")
    ]


def test_numeric_grounding_accepts_numbers_present_in_raw_evidence(seed_edition: dict) -> None:
    issues = run_rules(seed_edition, raw_evidence_pool=numeric_evidence_pool(seed_edition))
    assert by_rule(issues, "numeric_grounding") == []


def test_numeric_grounding_flags_hallucinated_room_count(seed_edition: dict) -> None:
    with_signing(seed_edition)
    pool = numeric_evidence_pool(seed_edition)
    seed_edition["signings_today"][0]["rooms"] = 9999
    issues = by_rule(run_rules(seed_edition, raw_evidence_pool=pool), "numeric_grounding")
    assert len(issues) == 1
    assert issues[0]["path"] == "signings_today[0].rooms"
    assert "9999" in issues[0]["message"]
    assert issues[0]["severity"] == "error"


def test_numeric_grounding_warns_when_evidence_is_missing(seed_edition: dict) -> None:
    with_signing(seed_edition)
    issues = by_rule(run_rules(seed_edition, raw_evidence_pool=[]), "numeric_grounding")
    assert issues
    assert all(issue["rule"] == "numeric_grounding" for issue in issues)
    assert any(issue["severity"] == "warning" for issue in issues)


def test_metrics_match_arrays_rule_reports_manual_mismatch(seed_edition: dict) -> None:
    seed_edition["summary"]["metrics"]["stories_count"] = 999
    issues = by_rule(run_rules(seed_edition), "metrics_match_arrays")
    assert any(issue["path"] == "summary.metrics.stories_count" for issue in issues)


def test_catalog_rule_flags_invalid_group_camp_and_brand_tier() -> None:
    catalog = json.loads((DATA / "catalog.json").read_text(encoding="utf-8"))
    catalog["groups"][0]["camp"] = "unknown_camp"
    catalog["brands"][0]["tier"] = "super_luxury"
    issues = validate_catalog(catalog)
    assert any("groups[0].camp" == issue["path"] for issue in issues)
    assert any("brands[0].tier" == issue["path"] for issue in issues)


def test_validate_and_repair_handles_non_dict_input() -> None:
    cleaned, issues = validate_and_repair([])
    assert cleaned == []
    assert issues[0]["rule"] == "schema_required"
    assert issues[0]["severity"] == "error"
