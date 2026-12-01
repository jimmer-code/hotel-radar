from __future__ import annotations

import copy
import json
from pathlib import Path

from hradar import config
from hradar.__main__ import main
from hradar.edition import publish_edition, write_json_atomic
from hradar.monthly import build_monthly_report, publish_monthly_report
from hradar.monthly_models import (
    compute_city_supply_summary,
    enrich_demand_markets,
    enrich_transactions,
    merge_macro_cost,
    normalize_watchlist,
)
from hradar.validation.monthly_rules import REQUIRED_SECTIONS, validate_monthly_report


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def valid_report(month: str = "2026-11") -> dict:
    report = {"schema_version": 1, "month": month, "title": "东南亚市场洞察", "cutoff_date": f"{month}-26", "generated_at": "2026-11-26T00:00:00Z"}
    for section in REQUIRED_SECTIONS:
        report[section] = {"overview": "测试章节"}
    report["demand_performance"]["methodology_disclaimer"] = "统计口径不同，不构成直接排名。"
    report["demand_performance"]["markets"] = []
    report["investment_property"]["disclaimer"] = "以上为公开披露的部分交易案例，并非交易总量统计。"
    report["investment_property"]["transactions"] = []
    report["supply_pipeline"]["watchlist_items"] = []
    return report


def test_enrich_demand_markets_computes_progress_china_share_and_malaysia_trend() -> None:
    markets = [{
        "iso": "MYS",
        "arrivals_ytd_m": 20.0,
        "arrivals_target_m": 25.0,
        "china_arrivals_m": 5.0,
        "monthly_trend": [{"month": "2026-01", "arrivals_m": 1.1, "occupancy_pct": 61.0}],
    }]
    official = {"malaysia_arrivals": [
        {"month": "2026-02", "arrivals": 1400000},
        {"month": "2026-01", "arrivals_m": 1.2, "occupancy_pct": 62.5},
    ]}
    rows = enrich_demand_markets(markets, official)
    assert rows[0]["target_progress_pct"] == 80.0
    assert rows[0]["china_share_pct"] == 25.0
    assert rows[0]["monthly_trend"] == [
        {"month": "2026-01", "arrivals_m": 1.2, "occupancy_pct": 62.5},
        {"month": "2026-02", "arrivals_m": 1.4},
    ]


def test_enrich_transactions_recomputes_price_per_key_and_usd() -> None:
    rows = enrich_transactions([{
        "id": "tx-1",
        "rooms": 475,
        "currency": "SGD",
        "deal_value_local": 468800000,
        "deal_value_usd_m": 1.0,
        "price_per_key_local": 1,
        "price_per_key_usd_k": 1.0,
        "deal_value_display": "4.688 亿新元",
        "conversion_lead": True,
    }], {"SGD": 1.34})
    row = rows[0]
    assert row["price_per_key_local"] == 986947
    assert row["deal_value_usd_m"] == 349.9
    assert row["price_per_key_usd_k"] == 736.5
    assert row["price_per_key_display"] == "约 98.69 万新元/间"
    assert row["deal_value_display"] == "4.688 亿新元"
    assert row["conversion_lead"] is True


def test_compute_city_supply_summary_aggregates_and_sorts() -> None:
    rows = compute_city_supply_summary([
        {"city": "吉隆坡", "country_iso": "MYS", "country_zh": "马来西亚", "rooms": 100, "tier": "luxury"},
        {"city": "吉隆坡", "country_iso": "MYS", "country_zh": "马来西亚", "rooms": 200, "tier": "luxury"},
        {"city": "曼谷", "country_iso": "THA", "country_zh": "泰国", "rooms": 250, "tier": "upscale"},
        {"city": "新山", "country_iso": "MYS", "country_zh": "马来西亚", "rooms": None, "tier": "midscale"},
    ])
    assert rows[0]["city"] == "吉隆坡"
    assert rows[0]["projects"] == 2
    assert rows[0]["rooms"] == 300
    assert rows[0]["dominant_tier"] == "奢华"
    assert [row["city"] for row in rows] == ["吉隆坡", "曼谷", "新山"]


def test_normalize_watchlist_merges_business_key_preserves_manual_and_adds_signings() -> None:
    incoming = [{
        "id": "wl-incoming",
        "hotel_name": "吉隆坡华尔道夫酒店",
        "city": "吉隆坡",
        "country_iso": "MYS",
        "status": "planned",
        "rooms": 200,
        "tier": "luxury",
    }, {
        "hotel_name": "状态异常项目",
        "city": "曼谷",
        "country_iso": "THA",
        "status": "bad-status",
    }]
    existing = [{
        "id": "wl-manual",
        "hotel_name": "吉隆坡华尔道夫酒店",
        "city": "吉隆坡",
        "country_iso": "MYS",
        "status": "confirmed",
        "rooms": 268,
        "tier": "luxury",
        "source_name": "人工核实",
        "last_verified": "2026-10-31",
    }]
    signings = [{
        "id": "sg-open",
        "date": "2026-11-01",
        "hotel_name": "吉隆坡华尔道夫酒店",
        "group_id": "hilton",
        "group_name": "希尔顿集团",
        "brand": "Waldorf Astoria",
        "country_iso": "MYS",
        "city": "吉隆坡",
        "action": "opening",
        "action_label": "开业",
    }, {
        "id": "sg-new",
        "date": "2026-11-05",
        "group_id": "marriott",
        "group_name": "万豪国际",
        "brand": "JW Marriott",
        "country_iso": "MYS",
        "city": "新山",
        "rooms": 410,
        "tier": "luxury",
        "action": "signing",
        "action_label": "新签约",
        "expected_open": "2027-01",
    }, {
        "id": "sg-broad",
        "date": "2026-11-05",
        "group_id": "marriott",
        "group_name": "万豪国际",
        "brand": "Courtyard",
        "country_iso": "PHL",
        "city": "马尼拉及东南亚多城",
        "action": "signing",
    }]
    rows = normalize_watchlist(incoming, existing_items=existing, signings=signings)
    by_hotel = {row["hotel_name"]: row for row in rows}
    waldorf = by_hotel["吉隆坡华尔道夫酒店"]
    assert waldorf["id"] == "wl-manual"
    assert waldorf["rooms"] == 268
    assert waldorf["source_name"] == "人工核实"
    assert waldorf["status"] == "opened"
    assert waldorf["status_label"] == "已开业"
    assert waldorf["last_verified"] == "2026-11-01"
    assert by_hotel["新山JW Marriott项目"]["status"] == "planned"
    assert by_hotel["状态异常项目"]["status"] == "watching"
    assert not any("马尼拉" in row["hotel_name"] for row in rows)


def test_merge_macro_cost_seed_wins_and_official_fills_missing() -> None:
    seed = {
        "policy_rates": [{"iso": "IDN", "rate_pct": 6.0, "decision_date": "2026-11-18"}],
        "gdp_growth": [{"iso": "THA", "forecast_2026_pct": 2.4}],
        "fx_snapshot": [{"code": "THB", "usd_rate": 34.0}],
    }
    macro = {"fx": [{"code": "THB", "usd_rate": 34.4}], "commodities": [{"code": "BRENT", "price": 73.4}]}
    official = {
        "policy_rates": [{"iso": "IDN", "rate_pct": 5.75, "prev_rate_pct": 5.5}, {"iso": "MYS", "rate_pct": 3.0}],
        "gdp_growth": [{"iso": "THA", "actual_2025_pct": 2.44}],
        "fx_history": {"base": "USD", "series": {"THB": [{"date": "2026-09-01", "usd_rate": 34.1}]}},
    }
    merged = merge_macro_cost(seed, macro, official)
    rates = {row["iso"]: row for row in merged["policy_rates"]}
    assert rates["IDN"]["rate_pct"] == 6.0
    assert rates["IDN"]["prev_rate_pct"] == 5.5
    assert rates["MYS"]["rate_pct"] == 3.0
    assert merged["gdp_growth"][0]["actual_2025_pct"] == 2.44
    assert merged["fx_snapshot"][0]["usd_rate"] == 34.4
    assert merged["commodities"][0]["code"] == "BRENT"
    assert merged["fx_history"]["series"]["THB"][0]["usd_rate"] == 34.1
    assert "status" not in rates["IDN"]


def test_monthly_rules_validate_sections_disclaimers_status_and_scrubs_banlist() -> None:
    report = valid_report()
    report["executive_summary"]["overview"] = "重磅消息：市场升温"
    report["supply_pipeline"]["watchlist_items"] = [{"hotel_name": "x", "status": "bad"}]
    cleaned, issues = validate_monthly_report(report, banlist=["重磅"])
    assert "重磅" not in cleaned["executive_summary"]["overview"]
    assert any(issue["rule"] == "banlist_wording_scrubbed" for issue in issues)
    assert any(issue["rule"] == "watchlist_status_enum" and issue["severity"] == "error" for issue in issues)

    missing, missing_issues = validate_monthly_report({"month": "2026-11"}, banlist=[])
    assert sum(issue["rule"] == "monthly_required_sections" for issue in missing_issues) == len(REQUIRED_SECTIONS)
    assert any(issue["rule"] == "methodology_disclaimer" for issue in missing_issues)
    assert any(issue["rule"] == "investment_disclaimer" for issue in missing_issues)
    assert missing == {"month": "2026-11"}


def test_publish_monthly_report_writes_ledgers_and_preserves_index_sections(tmp_path: Path) -> None:
    out = tmp_path / "data"
    out.mkdir(parents=True)
    write_json_atomic(out / "index.json", {
        "schema_version": 2,
        "latest": "2026-11-26",
        "latest_monthly": "2026-10",
        "editions": [{"edition": "2026-11-26", "path": "data/editions/2026-11-26.json"}],
        "weekly": [{"week": "2026-W47", "path": "data/weekly/2026-W47.json"}],
        "monthly": [
            {"month": "2026-11", "title": "旧版"},
            {"month": "2026-10", "title": "十月"},
        ],
    })
    report = valid_report("2026-11")
    report["supply_pipeline"]["watchlist_items"] = [{"id": "wl-1", "hotel_name": "测试酒店", "city": "吉隆坡", "status": "confirmed", "rooms": 100}]
    report["investment_property"]["transactions"] = [{"id": "tx-1", "date": "2026-11", "property_name": "测试交易", "rooms": 100, "deal_value_local": 1000000, "currency": "SGD"}]
    result = publish_monthly_report(out, report, catalog={"schema_version": 1, "groups": []})

    assert result["month"] == "2026-11"
    assert read_json(out / "monthly" / "2026-11.json")["month"] == "2026-11"
    assert read_json(out / "watchlist.json")["total"] == 1
    assert read_json(out / "transactions.json")["total"] == 1
    assert read_json(out / "catalog.json")["schema_version"] == 1
    index = read_json(out / "index.json")
    assert index["schema_version"] == 2
    assert index["latest"] == "2026-11-26"
    assert index["latest_monthly"] == "2026-11"
    assert [row["month"] for row in index["monthly"]] == ["2026-11", "2026-10"]
    assert index["monthly"][0]["path"] == "data/monthly/2026-11.json"
    assert index["editions"][0]["edition"] == "2026-11-26"
    assert index["weekly"][0]["week"] == "2026-W47"
    assert not list(out.rglob("*.tmp"))


def test_publish_edition_preserves_existing_monthly_index(tmp_path: Path) -> None:
    out = tmp_path / "data"
    out.mkdir(parents=True)
    write_json_atomic(out / "index.json", {
        "schema_version": 2,
        "latest": "2026-11-25",
        "latest_monthly": "2026-11",
        "monthly": [{"month": "2026-11", "path": "data/monthly/2026-11.json"}],
        "editions": [],
        "weekly": [{"week": "2026-W47"}],
    })
    edition = {
        "schema_version": 1,
        "edition": "2026-11-26",
        "generated_at": "2026-11-26T00:00:00Z",
        "summary": {"headline": "测试", "metrics": {"stories_count": 0, "new_signings_count": 0}},
        "stories": [],
        "signings_today": [],
    }
    publish_edition(out, edition, catalog={"schema_version": 1})
    index = read_json(out / "index.json")
    assert index["schema_version"] == 2
    assert index["latest"] == "2026-11-26"
    assert index["latest_monthly"] == "2026-11"
    assert index["monthly"] == [{"month": "2026-11", "path": "data/monthly/2026-11.json"}]
    assert index["weekly"] == [{"week": "2026-W47"}]


def test_build_monthly_report_uses_seed_and_recomputes_deterministic_fields(tmp_path: Path, monkeypatch) -> None:
    industry_dir = tmp_path / "industry"
    industry_dir.mkdir()
    seed = valid_report("2027-01")
    seed["title"] = "种子标题"
    seed["demand_performance"]["markets"] = [{"iso": "MYS", "arrivals_ytd_m": 2.0, "arrivals_target_m": 4.0, "china_arrivals_m": 1.0}]
    seed["macro_cost"] = {"fx_snapshot": [{"code": "SGD", "usd_rate": 1.34}], "policy_rates": [], "gdp_growth": []}
    seed["supply_pipeline"]["watchlist_items"] = [{"source_url": "https://example.com/src", "last_verified": "2027-01-05", "id": "wl-seed", "hotel_name": "种子酒店", "city": "吉隆坡", "country_iso": "MYS", "rooms": 120, "tier": "luxury", "status": "confirmed"}]
    seed["investment_property"]["transactions"] = [{"source_url": "https://example.com/src", "last_verified": "2027-01-05", "id": "tx-seed", "date": "2027-01", "property_name": "种子交易", "city": "新加坡", "rooms": 100, "currency": "SGD", "deal_value_local": 13400000, "price_per_key_usd_k": 1.0}]
    write_json_atomic(industry_dir / "monthly_seed_2027_01.json", seed)
    monkeypatch.setattr(config, "INDUSTRY_DIR", industry_dir)

    report, issues = build_monthly_report("2027-01", tmp_path / "data", no_llm=True, offline=True)
    assert report["title"] == "种子标题"
    assert report["demand_performance"]["markets"][0]["target_progress_pct"] == 50.0
    assert report["demand_performance"]["markets"][0]["china_share_pct"] == 50.0
    tx = report["investment_property"]["transactions"][0]
    assert tx["price_per_key_local"] == 134000
    assert tx["deal_value_usd_m"] == 10.0
    assert tx["price_per_key_usd_k"] == 100.0
    assert report["supply_pipeline"]["city_supply_summary"][0]["rooms"] == 120
    assert not [issue for issue in issues if issue.get("severity") == "error"]


def test_cli_monthly_no_llm_offline_end_to_end(tmp_path: Path) -> None:
    out = tmp_path / "data"
    editions = out / "editions"
    editions.mkdir(parents=True)
    signing = {
        "id": "sg-20270115-01",
        "date": "2027-01-15",
        "story_id": "st-1",
        "group_id": "hilton",
        "group_name": "希尔顿集团",
        "group_camp": "global",
        "brand": "Waldorf Astoria",
        "tier": "luxury",
        "action": "signing",
        "action_label": "新签约",
        "country_iso": "MYS",
        "country_zh": "马来西亚",
        "city": "吉隆坡",
        "rooms": 268,
        "expected_open": "2027-10",
        "partner": "测试业主",
        "summary": "吉隆坡奢华项目签约",
        "source_name": "测试来源",
        "source_url": "https://example.com/source",
    }
    edition = {
        "schema_version": 1,
        "edition": "2027-01-15",
        "generated_at": "2027-01-15T00:00:00Z",
        "summary": {"headline": "测试日报", "overview": "测试", "metrics": {}},
        "stories": [{"id": "st-1", "title": "测试签约", "category_label": "签约与开业", "sources": [{"name": "测试来源", "url": "https://example.com/source"}]}],
        "signings_today": [signing],
    }
    write_json_atomic(editions / "2027-01-15.json", edition)
    write_json_atomic(out / "signings.json", {"schema_version": 1, "items": [signing]})
    write_json_atomic(out / "transactions.json", {"schema_version": 1, "items": [{"source_url": "https://example.com/src", "last_verified": "2027-01-05", "id": "tx-1", "date": "2027-01", "property_name": "测试酒店", "city": "新加坡", "rooms": 100, "currency": "SGD", "deal_value_local": 1000000}]})

    rc = main(["monthly", "--month", "2027-01", "--out", str(out), "--no-llm", "--offline-fallback"])
    assert rc == 0
    report = read_json(out / "monthly" / "2027-01.json")
    assert report["month"] == "2027-01"
    assert report["cutoff_date"] == "2027-01-15"
    assert report["supply_pipeline"]["watchlist_items"][0]["status"] == "planned"
    assert report["supply_pipeline"]["city_supply_summary"][0]["rooms"] == 268
    assert report["investment_property"]["transactions"][0]["price_per_key_local"] == 10000
    assert read_json(out / "watchlist.json")["total"] == 1
    assert read_json(out / "transactions.json")["total"] == 1
    index = read_json(out / "index.json")
    assert index["schema_version"] == 2
    assert index["latest_monthly"] == "2027-01"
    assert index["monthly"][0]["path"] == "data/monthly/2027-01.json"


def test_enrich_transactions_accepts_usd_per_local_rate_input() -> None:
    rows = enrich_transactions([{"rooms": 100, "currency": "SGD", "deal_value_local": 1000000}], {"SGD": 0.7463})
    assert rows[0]["price_per_key_local"] == 10000
    assert rows[0]["deal_value_usd_m"] == 0.7
    assert rows[0]["price_per_key_usd_k"] == 7.5


def test_normalize_watchlist_skips_multi_property_portfolio_without_hotel_name() -> None:
    rows = normalize_watchlist([], signings=[{
        "date": "2026-11-26",
        "group_id": "hilton",
        "group_name": "希尔顿",
        "brand": "Signia / Canopy",
        "country_iso": "VNM",
        "city": "富国岛",
        "rooms": 2360,
        "properties_count": 4,
        "action": "signing",
    }])
    assert rows == []


def test_offline_build_uses_macro_from_latest_edition(tmp_path: Path) -> None:
    out = tmp_path / "data"
    editions = out / "editions"
    editions.mkdir(parents=True)
    write_json_atomic(editions / "2027-01-15.json", {
        "edition": "2027-01-15",
        "stories": [],
        "signings_today": [],
        "operating_factors": {"macro": {"fx": [{"code": "SGD", "usd_rate": 1.25}], "commodities": []}},
    })
    write_json_atomic(out / "transactions.json", {"schema_version": 1, "items": [{"source_url": "https://example.com/src", "last_verified": "2027-01-05", "id": "tx-offline", "date": "2027-01", "property_name": "离线交易", "rooms": 100, "currency": "SGD", "deal_value_local": 1250000}]})
    report, issues = build_monthly_report("2027-01", out, no_llm=True, offline=True)
    assert report["macro_cost"]["fx_snapshot"][0]["usd_rate"] == 1.25
    assert report["investment_property"]["transactions"][0]["deal_value_usd_m"] == 1.0
    assert not [issue for issue in issues if issue.get("severity") == "error"]
