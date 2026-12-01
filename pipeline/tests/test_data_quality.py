"""2026-11-30 数据审计问题的回归测试：签约台账、观察名单与供应、交易换算、来源与宏观、底库。"""

from __future__ import annotations

import base64
import copy
import json
from datetime import date
from pathlib import Path

import pytest

from hradar import TaxonomyView
from hradar.validation.published import ledger_issues as _ledger_issues
from hradar.catalog import build_catalog
from hradar.cluster import _item_entities
from hradar.edition import publish_edition, write_json_atomic
from hradar.gnews import decode_google_news_url, link_fields
from hradar.industry import load_taxonomy
from hradar.monthly_models import compute_city_supply_summary, enrich_transactions, normalize_watchlist
from hradar.pipeline_stages.evidence import evidence_level, strip_unsupported_undisclosed
from hradar.signings import clean_ledger, ledger_rejection, same_event
from hradar.validation import validate_and_repair
from hradar.validation.monthly_checks import check_city_supply, check_transactions, check_watchlist
from hradar.validation.monthly_rules import validate_monthly_report

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "web" / "data"
GNEWS = "https://news.google.com/rss/articles/CBMiigFBVV95cUxOZWZoNld2UHhuRE13Q?oc=5"


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def signing(**overrides) -> dict:
    row = {
        "id": "sg-x", "date": "2026-11-26", "story_id": "st-x", "group_id": "hilton", "group_name": "希尔顿集团",
        "group_camp": "global", "brand": "Signia by Hilton / Canopy / Tapestry", "tier": "upper_upscale",
        "action": "signing", "action_label": "新签约", "country_iso": "VNM", "country_zh": "越南", "city": "富国岛",
        "rooms": 2360, "properties_count": 4, "summary": "希尔顿与 Sun Group 在富国岛打包签约四家酒店",
        "source_name": "Hospitality Net", "source_url": "https://www.hospitalitynet.org/",
    }
    row.update(overrides)
    return row


# ------------------------------------------------------------------ 签约台账：事件去重
def test_same_event_across_days_and_urls_collapses_to_one_record() -> None:
    rows = [
        signing(id="sg-20261126-01"),
        signing(id="sg-20261127-01", date="2026-11-27", brand="未披露", rooms=2369,
                source_url="https://stories.hilton.com/releases/hilton-and-sun-group-expand-strategic-partnership"),
        signing(id="sg-20261128-01", date="2026-11-28", brand="未披露", rooms=2369, source_name="Google News",
                source_url=GNEWS),
        signing(id="sg-20261129-01", date="2026-11-29", brand="未披露", rooms=2369,
                source_url="https://www.ttgasia.com/2026/11/27/hilton-sun-group-expand-phu-quoc/"),
    ]
    kept, rejected = clean_ledger(rows)
    assert rejected == []
    assert len(kept) == 1
    event = kept[0]
    assert event["id"] == "sg-20261126-01" and event["date"] == "2026-11-26"
    assert event["rooms"] == 2369  # 取最可追溯来源（官方新闻室）的房量
    assert event["source_url"].startswith("https://stories.hilton.com/")
    assert event["brand"] == "Signia by Hilton / Canopy / Tapestry"  # 占位“未披露”不覆盖真实品牌
    assert event["report_dates"] == ["2026-11-26", "2026-11-27", "2026-11-28", "2026-11-29"]
    assert event["merged_ids"] == ["sg-20261127-01", "sg-20261128-01", "sg-20261129-01"]


def test_same_opening_with_missing_city_and_rewritten_summary_is_one_event() -> None:
    base = dict(group_id="jinjiang", group_name="锦江国际", brand="锦江都城", action="opening", country_iso="LAO",
                rooms=None, properties_count=1)
    rows = [
        signing(id="sg-a", date="2026-11-27", city="琅勃拉邦", summary="锦江都城东南亚首店在老挝琅勃拉邦开业", **base),
        signing(id="sg-b", date="2026-11-30", city="琅勃拉邦", summary="锦江都城东南亚首店开业", **base),
        signing(id="sg-c", date="2026-11-30", city=None, brand="未披露", summary="锦江在老挝开出一家酒店",
                **{k: v for k, v in base.items() if k != "brand"}),
    ]
    kept, _ = clean_ledger(rows)
    assert [row["id"] for row in kept] == ["sg-a"]


def test_unknown_group_same_hotel_matched_by_name_text() -> None:
    a = signing(id="sg-a", group_id="unknown", brand="Mandarin Oriental", action="opening", country_iso="PHL",
                city="马尼拉", rooms=None, properties_count=1, summary="文华东方在马尼拉马卡蒂 Ayala Triangle 的酒店开业")
    b = signing(id="sg-b", date="2026-11-27", group_id="unknown", brand="未披露", action="opening", country_iso="PHL",
                city="马尼拉", rooms=None, properties_count=1, summary="文华东方马尼拉酒店在马卡蒂阿亚拉三角区重新开业")
    assert same_event(a, b)


def test_different_events_are_not_merged() -> None:
    bangkok = dict(group_id="marriott", action="opening", country_iso="THA", city="曼谷", rooms=None, properties_count=1)
    courtyard = signing(id="sg-1", brand="Courtyard by Marriott", summary="万怡开业", **bangkok)
    jw = signing(id="sg-2", brand="JW Marriott", summary="JW 万豪开业", **bangkok)
    assert not same_event(courtyard, jw)  # 同集团同城但品牌不同
    assert not same_event(signing(id="a", rooms=300), signing(id="b", rooms=180))  # 房量冲突
    assert not same_event(signing(id="a"), signing(id="b", date="2026-08-01"))  # 超出日期邻近窗口
    assert not same_event(signing(id="a", canonical_id="e1"), signing(id="b", canonical_id="e2"))  # 人工指定不同事件
    assert same_event(signing(id="a", city="甲地", canonical_id="e1"), signing(id="b", city="乙地", canonical_id="e1"))


# ------------------------------------------------------------------ 签约台账：收录范围
@pytest.mark.parametrize("row, fragment", [
    (signing(country_iso="IND", city="海得拉巴", brand="Hotel101", rooms=625, properties_count=1), "非东南亚"),
    (signing(country_iso="JPN", city="东京", action="opening", rooms=None), "非东南亚"),
    (signing(country_iso="CHN", city="北京", action="opening", rooms=413, properties_count=1), "非东南亚"),
    (signing(country_iso=None, city=None, brand="voco", rooms=None, properties_count=1), "非东南亚"),
    (signing(city="马尼拉及东南亚多城", rooms=None, properties_count=None), "多城市"),
    (signing(country_iso="LAO", city="琅勃拉邦", action="signing", rooms=None, properties_count=None,
             summary="挂牌转让标的为老挝琅勃拉邦铂尔曼酒店100%股权"), "挂牌"),
    (signing(country_iso="IDN", city="雅加达", action="conversion", rooms=None, properties_count=None,
             summary="印尼中端与生活方式持续签约，加速下沉二线城市"), "战略"),
])
def test_non_sea_or_non_discrete_rows_are_rejected(row: dict, fragment: str) -> None:
    reason = ledger_rejection(row)
    assert reason and fragment in reason


def test_accor_thailand_portfolio_is_not_an_opening_regression_sg_20261127_04() -> None:
    row = signing(id="sg-20261127-04", group_id="accor", brand="未披露", action="opening", country_iso="THA",
                  city=None, rooms=1400, properties_count=85, summary="雅高在泰国运营85家酒店",
                  source_url="https://skift.com/2026/11/25/accor-warns-thailand-a-vietnamese-island-is-coming-for-your-tourists/")
    assert ledger_rejection(row) is not None
    # 就算摘要被改写，85 家 + 1400 间的“开业”在结构上也不成立
    assert ledger_rejection({**row, "summary": "雅高在泰国开业"}) is not None
    kept, rejected = clean_ledger([row])
    assert kept == [] and rejected[0]["id"] == "sg-20261127-04"


def test_publish_edition_cleans_existing_ledger_and_total_matches(tmp_path: Path) -> None:
    out = tmp_path / "data"
    out.mkdir()
    bad = [
        signing(id="sg-old-1"), signing(id="sg-old-2", date="2026-11-27", brand="未披露", rooms=2369,
                                         source_url="https://stories.hilton.com/releases/x"),
        signing(id="sg-old-cn", country_iso="CHN", city="北京", action="opening", rooms=413, properties_count=1),
    ]
    write_json_atomic(out / "signings.json", {"schema_version": 1, "total": 3, "items": bad})
    edition = {"edition": "2026-11-28", "generated_at": "2026-11-28T00:00:00Z", "stories": [],
               "signings_today": [signing(id="sg-20261128-01", date="2026-11-28", brand="未披露", rooms=2369,
                                          source_url=GNEWS)]}
    publish_edition(out, edition, {"groups": []})
    ledger = read_json(out / "signings.json")
    assert ledger["total"] == len(ledger["items"]) == 1
    assert ledger["items"][0]["id"] == "sg-old-1"
    assert _ledger_issues(ledger) == []


def test_publish_edition_drops_prior_events_and_out_of_scope_signings(tmp_path: Path) -> None:
    out = tmp_path / "data"
    out.mkdir()
    prior = signing(id="sg-prior", date="2026-11-27", rooms=2369)
    write_json_atomic(out / "signings.json", {
        "schema_version": 1, "updated_at": "2026-11-27T00:00:00Z", "window_days": 90,
        "total": 1, "items": [prior],
    })
    edition = {
        "edition": "2026-11-30", "generated_at": "2026-11-30T00:00:00Z", "stories": [],
        "signings_today": [
            signing(id="sg-repeat", date="2026-11-30", rooms=2369),
            signing(id="sg-new", date="2026-11-30", country_iso="MYS", country_zh="马来西亚", city="槟城",
                    group_id="marriott", group_name="万豪国际", brand="Tribute Portfolio", rooms=282,
                    action="opening", tier="upper_upscale", properties_count=1),
            signing(id="sg-cn", date="2026-11-30", country_iso="CHN", city="北京"),
        ],
        "summary": {"metrics": {}}, "destinations": [], "map_highlights": {},
    }
    publish_edition(out, edition, {"groups": []})

    latest = read_json(out / "latest.json")
    assert [row["id"] for row in latest["signings_today"]] == ["sg-new"]
    assert latest["summary"]["metrics"]["new_signings_count"] == 1
    ledger = read_json(out / "signings.json")
    assert {row["id"] for row in ledger["items"]} == {"sg-prior", "sg-new"}
    index = read_json(out / "index.json")
    assert index["editions"][0]["new_signings_count"] == 1


def test_publish_edition_rerun_same_day_keeps_today_signings(tmp_path: Path) -> None:
    out = tmp_path / "data"
    edition = {
        "edition": "2026-11-30", "generated_at": "2026-11-30T00:00:00Z", "stories": [],
        "signings_today": [signing(id="sg-today", date="2026-11-30", rooms=282, action="opening",
                                     properties_count=1)],
        "summary": {"metrics": {}}, "destinations": [], "map_highlights": {},
    }
    publish_edition(out, copy.deepcopy(edition), {"groups": []})
    first = read_json(out / "latest.json")
    publish_edition(out, copy.deepcopy(edition), {"groups": []}, prev_state=first)
    second = read_json(out / "latest.json")
    assert [row["id"] for row in second["signings_today"]] == ["sg-today"]
    assert second["summary"]["metrics"]["new_signings_count"] == 1


def test_check_flags_latest_signing_scope_and_ledger_mismatch() -> None:
    from hradar.validation.published import latest_signing_issues as _latest_signing_issues

    latest = {
        "stories": [],
        "signings_today": [signing(id="sg-cn", country_iso="CHN", city="北京")],
        "summary": {"metrics": {"new_signings_count": 1}},
        "destinations": [],
        "map_highlights": {"country_stats": {}},
    }
    issues = _latest_signing_issues(latest, {"items": []})
    assert any(issue["rule"] == "latest_signing_scope" for issue in issues)

    latest["signings_today"] = [signing(id="sg-x", group_id="unknown", brand="未披露", rooms=None)]
    issues = _latest_signing_issues(latest, {"items": [signing(id="sg-x", group_id="hilton",
                                                              brand="Signia by Hilton / Canopy / Tapestry",
                                                              rooms=2360)]})
    assert any(issue["rule"] == "latest_signing_ledger_mismatch" for issue in issues)


def test_published_signings_ledger_is_clean() -> None:
    ledger = read_json(DATA / "signings.json")
    assert _ledger_issues(ledger) == []
    assert ledger["total"] == len(ledger["items"])
    assert all(row["country_iso"] in {"VNM", "MYS", "LAO", "PHL", "IDN", "SGP"} for row in ledger["items"])
    assert not any(row["id"] == "sg-20261127-04" for row in ledger["items"])
    laos = next(row for row in ledger["items"] if row["country_iso"] == "LAO")
    assert laos["rooms"] == 126  # 公开披露 126 间，不是“未披露”


# ------------------------------------------------------------------ 观察名单与未来供应
def test_opened_watchlist_items_do_not_count_as_future_supply() -> None:
    items = [
        {"city": "吉隆坡", "country_iso": "MYS", "rooms": 268, "tier": "luxury", "status": "opened"},
        {"city": "吉隆坡", "country_iso": "MYS", "rooms": 481, "tier": "luxury", "status": "planned"},
        {"city": "槟城", "country_iso": "MYS", "rooms": 282, "tier": "upper_upscale", "status": "opened"},
    ]
    summary = compute_city_supply_summary(items)
    assert summary == [{"city": "吉隆坡", "country_iso": "MYS", "country_zh": None, "projects": 1, "rooms": 481,
                        "dominant_tier": "奢华"}]
    assert check_city_supply(items, summary) == []
    stale = [{"city": "吉隆坡", "country_iso": "MYS", "projects": 2, "rooms": 749}]
    assert any(i["rule"] == "city_supply_double_count" for i in check_city_supply(items, stale))


def test_watchlist_checks_flag_stale_status_and_brand_conflicts() -> None:
    items = [
        {"hotel_name": "槟城 The Bertam 臻品之选酒店", "brand": "Tribute Portfolio", "group_id": "marriott",
         "status": "planned", "expected_open": "2026-11-16"},
        {"hotel_name": "雅加达 Gelora 万豪酒店", "brand": "Marriott", "group_id": "marriott", "status": "planned",
         "progress_note": "TTG Asia 报道已于 11 月开业"},
        {"hotel_name": "梳邦万怡酒店", "brand": "Marriott", "group_id": "marriott", "status": "planned"},
        {"hotel_name": "新加坡 NoMad 酒店", "brand": "NoMad", "group_id": "accor", "status": "confirmed"},
    ]
    rules = [(i["rule"], i["path"]) for i in check_watchlist(items, "2026-11-26")]
    assert ("watchlist_stale_status", "supply_pipeline.watchlist_items[0].status") in rules
    assert ("watchlist_stale_status", "supply_pipeline.watchlist_items[1].status") in rules
    assert ("watchlist_brand_name_mismatch", "supply_pipeline.watchlist_items[2].brand") in rules
    assert ("watchlist_brand_group_mismatch", "supply_pipeline.watchlist_items[3].group_id") in rules


def test_newer_seed_correction_overrides_older_watchlist_ledger() -> None:
    existing = [{"id": "wl-kl-conrad", "hotel_name": "吉隆坡康莱德酒店", "city": "吉隆坡", "status": "confirmed",
                 "source_url": "https://stories.hilton.com/", "last_verified": "2026-11-26"}]
    seed = [{"id": "wl-kl-conrad", "hotel_name": "吉隆坡康莱德酒店", "city": "吉隆坡", "status": "planned",
             "source_url": None, "last_verified": "2026-11-30"}]
    row = normalize_watchlist(seed, existing_items=existing)[0]
    assert row["status"] == "planned" and row["source_url"] is None
    # 同日核实时仍以既有人工台账为准，状态取生命周期更靠后者
    same_day = [{**seed[0], "last_verified": "2026-11-26"}]
    assert normalize_watchlist(same_day, existing_items=existing)[0]["status"] == "confirmed"


def test_published_monthly_watchlist_reflects_verified_status_and_brands() -> None:
    report = read_json(DATA / "monthly" / "2026-11.json")
    _cleaned, issues = validate_monthly_report(report)
    assert [i for i in issues if i["severity"] == "error"] == []
    watch = {row["id"]: row for row in report["supply_pipeline"]["watchlist_items"]}
    assert watch["wl-sgp-nomad"]["group_id"] == "hilton" and watch["wl-sgp-nomad"]["rooms"] == 173
    assert watch["wl-penang-bertam-tribute"]["status"] == "opened" and watch["wl-penang-bertam-tribute"]["rooms"] == 282
    assert watch["wl-jkt-grogol-marriott"]["status"] == "opened" and watch["wl-jkt-grogol-marriott"]["rooms"] == 203
    assert watch["wl-bintan-ria"]["status"] == "opened" and watch["wl-bintan-ria"]["expected_open"] == "2026-08-12"
    assert watch["wl-kl-conrad"]["status"] == "planned"
    assert watch["wl-subang-marriott"]["brand"] == "Courtyard by Marriott"
    assert watch["wl-medan-marriott"]["brand"] == "Courtyard by Marriott"
    assert watch["wl-bki-marriott"]["brand"] == "Fairfield by Marriott"
    assert watch["wl-bali-sono-moon"]["expected_open"] == "2027Q1"
    assert "RTS" in watch["wl-jb-jw-marriott"]["progress_note"] and "同步开业" not in watch["wl-jb-jw-marriott"]["progress_note"]
    cities = {row["city"]: row for row in report["supply_pipeline"]["city_supply_summary"]}
    assert cities["吉隆坡"]["rooms"] == 781  # 华尔道夫已开业，不再计入
    assert "民丹岛" not in cities and cities["槟城"]["rooms"] == 195
    assert read_json(DATA / "watchlist.json")["items"] == report["supply_pipeline"]["watchlist_items"]


# ------------------------------------------------------------------ 交易换算
def test_moxy_local_usd_and_per_key_are_consistent() -> None:
    moxy = {"id": "tx-moxy", "rooms": 475, "currency": "SGD", "deal_value_local": 468_800_000, "fx_usd_rate": 1.34,
            "deal_value_usd_m": 363.5, "price_per_key_usd_k": 765.2}
    row = enrich_transactions([moxy], {"SGD": 1.2898})[0]  # 行内固定汇率优先于生成时快照
    assert row["price_per_key_local"] == 986_947
    assert row["deal_value_usd_m"] == 349.9 and row["price_per_key_usd_k"] == 736.5
    assert "1.34 新元" in row["fx_note"]
    assert check_transactions([row]) == []
    # 原线上错误：注释写 1 新元≈0.7463 美元，金额却按别的汇率算成 363.5m / 765.2k
    broken = {**moxy, "fx_usd_rate": None, "price_per_key_local": 986_947,
              "conversion_note": "美元换算按 1 新元≈0.7463 美元。"}
    rules = {i["rule"] for i in check_transactions([broken])}
    assert rules == {"transaction_usd_arithmetic"}
    assert any(i["rule"] == "transaction_fx_consistency"
               for i in check_transactions([{**row, "conversion_note": "按 1 美元≈1.29 新元"}]))


def test_published_transactions_are_arithmetically_consistent() -> None:
    items = {row["id"]: row for row in read_json(DATA / "transactions.json")["items"]}
    assert check_transactions(list(items.values())) == []
    assert items["tx-202611-sgp-moxy-clarke-quay"]["deal_value_usd_m"] == pytest.approx(366.7, abs=0.2)
    assert items["tx-202611-sgp-moxy-clarke-quay"]["price_per_key_usd_k"] == pytest.approx(772.1, abs=0.2)
    qt = items["tx-202611-sgp-qt-hotel"]
    assert qt["rooms"] == 134 and "家族办公室" in qt["buyer"] and qt["price_per_key_local"] >= 1_940_000
    oriental = items["tx-202611-mys-oriental-three-hotels"]
    assert oriental["date"] == "2025-11" and oriental["rooms"] == 365 + 340 + 282
    assert "2026" in oriental["closed_date"]


# ------------------------------------------------------------------ 来源、地理与“未披露”
def test_google_news_links_are_resolved_or_marked_weak() -> None:
    inner = b"\x08\x13\x22\x2bhttps://www.example.com/news/hotel-opening-1\xd2\x01\x00"
    token = base64.urlsafe_b64encode(inner).decode().rstrip("=")
    assert decode_google_news_url(f"https://news.google.com/rss/articles/{token}?oc=5") == "https://www.example.com/news/hotel-opening-1"
    fields = link_fields(GNEWS, "Khmer Times", "https://www.khmertimeskh.com")
    assert fields["link_status"] == "aggregator" and fields["publisher"] == "Khmer Times"
    gnews_only = {"items": [{"tier": "T2", "source_name": "Google News", "url": GNEWS, "link_status": "aggregator",
                             "summary": "x" * 400} for _ in range(4)], "summary": "y" * 600, "source_count": 4}
    assert evidence_level(gnews_only) == "weak"
    direct = copy.deepcopy(gnews_only)
    direct["items"][0].update(tier="T1", source_name="TTG Asia", url="https://www.ttgasia.com/a", link_status="direct")
    assert evidence_level(direct) in {"moderate", "strong"}


def test_gate_caps_evidence_when_all_sources_are_google_redirects() -> None:
    edition = read_json(DATA / "latest.json")
    edition["stories"][0]["evidence_level"] = "strong"
    edition["stories"][0]["sources"] = [{"name": "Google News", "tier": "T2", "url": GNEWS, "title": "t"}]
    cleaned, _ = validate_and_repair(edition)
    assert cleaned["stories"][0]["evidence_level"] == "weak"


@pytest.mark.parametrize("title, expected", [
    ("Vietnam, China account for over half of tourist arrivals as Thai market collapses", None),
    ("越南与中国客源合计占柬埔寨入境游客过半", "KHM"),
    ("柬埔寨前10个月入境国际游客降42.6%至272万人次", "KHM"),
    ("Hilton signs four hotels in Phu Quoc, Vietnam", "VNM"),
])
def test_source_market_countries_are_not_event_location(title: str, expected: str | None) -> None:
    view = TaxonomyView(load_taxonomy())
    assert _item_entities(title, "", view)["country_iso"] == expected


def test_unsupported_undisclosed_claims_are_removed() -> None:
    evidence = "Jin Jiang opens Metropolo Luang Prabang, its first hotel in Southeast Asia"
    assert strip_unsupported_undisclosed("锦江在老挝开出一家酒店，品牌与客房数未披露", evidence) == "锦江在老挝开出一家酒店"
    text = "越南与中国客源占入境游客过半。报道未披露统计口径与具体人数。"
    assert strip_unsupported_undisclosed(text, evidence) == "越南与中国客源占入境游客过半。"
    # 原文明确写了未披露时保留
    assert strip_unsupported_undisclosed("交易金额未披露", "terms were not disclosed") == "交易金额未披露"


# ------------------------------------------------------------------ 宏观：7 日窗口同源
def test_fx_7d_change_uses_same_source_window(monkeypatch) -> None:
    from datetime import datetime, timezone

    from hradar import macro

    calls: list[str] = []

    def fake_json(url: str, timeout: float = 12.0) -> dict:
        calls.append(url)
        if "frankfurter" in url and "latest" in url:
            return {"date": "2026-11-27", "rates": {"THB": 33.9, "IDR": 18378.0, "CNY": 6.65}}
        if "frankfurter" in url:
            return {"date": "2026-11-20", "rates": {"THB": 34.0, "IDR": 18378.0, "CNY": 6.65}}
        if "er-api" in url:
            return {"rates": {"VND": 25828.0}}
        if "2026-11-27.currency-api" in url:
            return {"usd": {"vnd": 25800.0}}
        if "2026-11-20.currency-api" in url:
            return {"usd": {"vnd": 25850.0}}
        raise AssertionError(url)

    monkeypatch.setattr(macro, "_http_json", fake_json)
    today, week_ago, basis = macro._fetch_rates(datetime(2026, 11, 30, 6, tzinfo=timezone.utc))
    rows = {row["code"]: row for row in macro._build_fx(today, week_ago, {"countries": []}, basis)}
    assert rows["IDR"]["change_7d_pct"] == 0.0  # 同源 ECB 两端，不再混入第三方历史源
    assert (rows["IDR"]["change_7d_from"], rows["IDR"]["change_7d_to"]) == ("2026-11-20", "2026-11-27")
    assert rows["VND"]["change_7d_source"] == "currency-api 日快照"
    assert rows["VND"]["change_7d_pct"] == round((25850.0 / 25800.0 - 1) * 100, 2)  # 两端同源，不拿 ER-API 即期做终点
    assert "11/20→11/27" in rows["THB"]["note"]


def test_commodity_notes_mark_fred_values_as_lagged(monkeypatch) -> None:
    from datetime import datetime, timezone

    from hradar import macro

    monkeypatch.setattr(macro, "_brent_from_fred", lambda now: {"price": 91.8, "change_pct": 0.66, "asof": "2026-11-24"})
    monkeypatch.setattr(macro, "_fred_series", lambda *a, **k: {"price": 4.85, "change_pct": -0.06, "asof": "2026-11-25"})
    rows = {row["code"]: row for row in macro._build_commodities(datetime(2026, 11, 30, tzinfo=timezone.utc))}
    assert rows["BRENT"]["asof"] == "2026-11-24" and rows["BRENT"]["lag_days"] == 6
    assert rows["BRENT"]["is_realtime"] is False and "非实时" in rows["BRENT"]["note"]
    assert rows["US10Y"]["asof"] == "2026-11-25" and "截至 2026-11-25" in rows["US10Y"]["note"]


# ------------------------------------------------------------------ 底库
def test_catalog_centara_and_hyatt_use_2026q3_figures() -> None:
    for catalog in (build_catalog(), read_json(DATA / "catalog.json")):
        groups = {row["id"]: row for row in catalog["groups"]}
        centara, hyatt = groups["centara"], groups["hyatt"]
        assert (centara["global_properties"], centara["global_rooms"], centara["pipeline_rooms"]) == (52, 11393, 8555)
        assert "2026Q3" in centara["as_of"] and "19,948" in centara["as_of"] and "2025" not in centara["as_of"]
        assert (hyatt["global_properties"], hyatt["global_rooms"], hyatt["pipeline_rooms"]) == (1584, 380217, 158000)
        assert "2026Q3" in hyatt["as_of"] and "年报" not in hyatt["as_of"]


def test_today_ledger_anchor_window_still_rolls_90_days() -> None:
    old = signing(id="sg-old", date="2026-08-01", city="岘港", rooms=300)
    kept, _ = clean_ledger([old, signing(id="sg-new")], anchor=date(2026, 11, 30), window_days=90)
    assert [row["id"] for row in kept] == ["sg-new"]


def test_policy_rate_override_only_when_decision_is_newer_than_bis_observation() -> None:
    from hradar.asean_stats import _apply_policy_overrides

    override = [{"iso": "IDN", "rate_pct": 6.0, "decision_date": "2026-11-18",
                 "observation_end_date": "2026-11-18"}]
    older = [{"iso": "IDN", "rate_pct": 5.75, "observation_end_date": "2026-10-31"}]
    assert _apply_policy_overrides(older, override)[0]["rate_pct"] == 6.0
    caught_up = [{"iso": "IDN", "rate_pct": 6.0, "observation_end_date": "2026-11-30"}]
    assert _apply_policy_overrides(caught_up, override)[0]["rate_pct"] == 6.0
    stale = [{"iso": "IDN", "rate_pct": 6.25, "observation_end_date": "2026-12-31"}]
    assert _apply_policy_overrides(stale, override)[0]["rate_pct"] == 6.25
