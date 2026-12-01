from __future__ import annotations

import json
from datetime import datetime, timezone

from hradar import asean_stats, macro

NOW = datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)


def test_policy_rates_parse_bis_csv_with_quoted_commas(monkeypatch) -> None:
    csv_text = "\n".join(
        [
            "FREQ,REF_AREA,TIME_PERIOD,OBS_VALUE,SUPP_INFO_BREAKS,TITLE",
            'M,ID,2026-08,5.50,"note, with comma","Central bank policy rates, Indonesia"',
            'M,ID,2026-09,5.75,"note, with comma","Central bank policy rates, Indonesia"',
            'M,PH,2026-08,5.75,"","Central bank policy rates, Philippines"',
            'M,PH,2026-09,5.50,"","Central bank policy rates, Philippines"',
            'M,MY,2026-08,3.00,"","Central bank policy rates, Malaysia"',
            'M,MY,2026-09,3.00,"","Central bank policy rates, Malaysia"',
            'M,TH,2026-08,2.50,"","Central bank policy rates, Thailand"',
            'M,TH,2026-09,2.25,"","Central bank policy rates, Thailand"',
        ]
    )
    monkeypatch.setattr(asean_stats, "_http_text", lambda url, timeout=12.0: csv_text)
    monkeypatch.setattr(asean_stats, "_load_policy_overrides", lambda: [])

    rows = asean_stats.fetch_policy_rates(NOW)

    assert [row["iso"] for row in rows] == ["IDN", "PHL", "MYS", "THA"]
    indonesia = rows[0]
    assert indonesia["central_bank"] == "印尼央行（BI）"
    assert indonesia["rate_name"] == "BI-Rate"
    assert indonesia["rate_pct"] == 5.75
    assert indonesia["prev_rate_pct"] == 5.5
    assert indonesia["change_bps"] == 25
    assert indonesia["stance"] == "tightening"
    assert indonesia["decision_date"] is None
    assert indonesia["rate_month"] == "2026-09"
    assert indonesia["observation_end_date"] == "2026-09-30"
    assert indonesia["source"] == "BIS / 各国央行"
    assert rows[1]["stance"] == "easing"
    assert rows[2]["stance"] == "hold"
    assert rows[3]["change_bps"] == -25


def test_policy_rates_network_failure_returns_empty_list(monkeypatch) -> None:
    def raise_network(url, timeout=12.0):
        raise TimeoutError("offline")

    monkeypatch.setattr(asean_stats, "_http_text", raise_network)
    assert asean_stats.fetch_policy_rates(NOW) == []


def test_fx_history_uses_90_day_frankfurter_interval_and_converts_cny(monkeypatch) -> None:
    calls: list[str] = []

    def fake_json(url, timeout=12.0):
        calls.append(url)
        return {
            "base": "USD",
            "rates": {
                "2026-09-01": {"CNY": 7.0, "IDR": 14000.0, "THB": 35.0},
                "2026-09-02": {"CNY": 7.0, "IDR": 14140.0, "THB": 35.7},
            },
        }

    monkeypatch.setattr(asean_stats, "_http_json", fake_json)
    monkeypatch.setattr(asean_stats, "_fetch_vnd_history", lambda start, end: [])

    result = asean_stats.fetch_fx_history(NOW, days=90)

    assert result["base"] == "USD"
    assert result["window_days"] == 90
    assert "/2026-09-01..2026-11-30?" in calls[0]
    assert "symbols=THB,SGD,MYR,IDR,PHP,CNY" in calls[0]
    assert result["series"]["IDR"] == [
        {"date": "2026-09-01", "usd_rate": 14000.0, "cny_to_local": 2000.0},
        {"date": "2026-09-02", "usd_rate": 14140.0, "cny_to_local": 2020.0},
    ]
    assert result["series"]["THB"][0]["cny_to_local"] == 5.0
    assert result["series"]["CNY"][0]["cny_to_local"] == 1.0


def test_fx_history_can_include_vnd_from_daily_snapshot_source(monkeypatch) -> None:
    def fake_json(url, timeout=12.0):
        if "frankfurter" in url:
            return {"rates": {"2026-11-30": {"CNY": 6.5, "THB": 32.5}}}
        return {"usd": {"vnd": "26000", "cny": "6.5"}}

    monkeypatch.setattr(asean_stats, "_http_json", fake_json)
    result = asean_stats.fetch_fx_history(NOW, days=7)

    assert "VND" in result["series"]
    assert result["series"]["VND"][-1]["usd_rate"] == 26000.0
    assert result["series"]["VND"][-1]["cny_to_local"] == 4000.0


def test_fetch_gdp_growth_parses_world_bank_json(monkeypatch) -> None:
    payload = [
        {"page": 1, "total": 4},
        [
            {"countryiso3code": "IDN", "date": "2025", "value": 5.10808},
            {"countryiso3code": "IDN", "date": "2024", "value": 5.03257},
            {"countryiso3code": "THA", "date": "2025", "value": 2.4444},
            {"countryiso3code": "THA", "date": "2024", "value": 2.1111},
            {"countryiso3code": "VNM", "date": "2025", "value": None},
        ],
    ]
    monkeypatch.setattr(asean_stats, "_http_json", lambda url, timeout=12.0: payload)

    rows = asean_stats.fetch_gdp_growth()

    assert [row["iso"] for row in rows] == ["IDN", "THA"]
    assert rows[0]["country_zh"] == "印度尼西亚"
    assert rows[0]["actual_year"] == 2025
    assert rows[0]["actual_2025_pct"] == 5.11
    assert rows[0]["actual_latest_pct"] == 5.11
    assert rows[0]["previous_year"] == 2024
    assert rows[0]["previous_pct"] == 5.03
    assert rows[0]["forecast_2026_pct"] is None
    assert rows[0]["source"] == "World Bank"


def test_malaysia_arrivals_parses_dosm_json_and_normalizes_month(monkeypatch) -> None:
    payload = [
        {"date": "2026-09-01", "country": "ALL", "arrivals": 3546658},
        {"date": "2026-08-01", "country": "ALL", "arrivals": "3806796"},
        {"date": "bad-date", "country": "ALL", "arrivals": 1},
        {"date": "2026-09-01", "country": "ALL", "arrivals": 1},
    ]
    monkeypatch.setattr(asean_stats, "_http_json", lambda url, timeout=12.0: payload)

    rows = asean_stats.fetch_malaysia_arrivals(limit=12)

    assert rows == [
        {"month": "2026-09", "arrivals": 3546658, "source": "DOSM Malaysia"},
        {"month": "2026-08", "arrivals": 3806796, "source": "DOSM Malaysia"},
    ]


def test_singapore_hotel_stats_normalizes_wide_annual_records(monkeypatch) -> None:
    payload = {
        "success": True,
        "result": {
            "records": [
                {"DataSeries": "Average Occupancy Rate", "2023": "80.5", "2024": "81.4", "2025": "82", "_id": 2},
                {"DataSeries": "Number Of Gazetted Hotels (At End Year)", "2023": "254", "2024": "281", "2025": "285", "_id": 1},
            ]
        },
    }
    monkeypatch.setattr(asean_stats, "_http_json", lambda url, timeout=12.0: payload)

    rows = asean_stats.fetch_singapore_hotel_stats(limit=2)

    assert rows == [
        {
            "period": "2024",
            "year": 2024,
            "occupancy_pct": 81.4,
            "gazetted_hotels": 281,
            "source": "data.gov.sg / Singapore Tourism Board",
        },
        {
            "period": "2025",
            "year": 2025,
            "occupancy_pct": 82,
            "gazetted_hotels": 285,
            "source": "data.gov.sg / Singapore Tourism Board",
        },
    ]


def _patch_all_empty(monkeypatch) -> None:
    monkeypatch.setattr(asean_stats, "fetch_policy_rates", lambda *args, **kwargs: [])
    monkeypatch.setattr(asean_stats, "fetch_fx_history", lambda *args, **kwargs: {"base": "USD", "window_days": 90, "series": {}})
    monkeypatch.setattr(asean_stats, "fetch_gdp_growth", lambda *args, **kwargs: [])
    monkeypatch.setattr(asean_stats, "fetch_malaysia_arrivals", lambda *args, **kwargs: [])
    monkeypatch.setattr(asean_stats, "fetch_singapore_hotel_stats", lambda *args, **kwargs: [])


def test_official_stats_writes_cache_and_uses_it_when_all_sources_fail(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(asean_stats.config, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(asean_stats, "fetch_policy_rates", lambda *args, **kwargs: [{"iso": "IDN", "rate_pct": 5.75}])
    monkeypatch.setattr(
        asean_stats,
        "fetch_fx_history",
        lambda *args, **kwargs: {"base": "USD", "window_days": 90, "series": {"IDR": [{"date": "2026-11-30"}]}},
    )
    monkeypatch.setattr(asean_stats, "fetch_gdp_growth", lambda *args, **kwargs: [{"iso": "IDN"}])
    monkeypatch.setattr(asean_stats, "fetch_malaysia_arrivals", lambda *args, **kwargs: [{"month": "2026-09"}])
    monkeypatch.setattr(asean_stats, "fetch_singapore_hotel_stats", lambda *args, **kwargs: [{"series_key": "average_occupancy_rate"}])

    fresh = asean_stats.fetch_asean_official_stats(NOW)

    cache_path = tmp_path / "asean-stats-last.json"
    assert cache_path.exists()
    cached_payload = json.loads(cache_path.read_text(encoding="utf-8"))
    assert cached_payload["policy_rates"] == fresh["policy_rates"]
    assert cached_payload["fx_history"]["series"]["IDR"]

    _patch_all_empty(monkeypatch)
    fallback = asean_stats.fetch_asean_official_stats(NOW)
    assert fallback == fresh

    cache_path.unlink()
    empty = asean_stats.fetch_asean_official_stats(NOW)
    assert empty["policy_rates"] == []
    assert empty["fx_history"] == {}
    assert empty["gdp_growth"] == []
    assert empty["malaysia_arrivals"] == []
    assert empty["singapore_hotel_stats"] == []


def test_official_stats_partial_failure_fills_missing_sections_from_cache(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(asean_stats.config, "CACHE_DIR", tmp_path)
    cached = {
        "asof": "2026-11-29T00:00:00Z",
        "policy_rates": [{"iso": "THA"}],
        "fx_history": {"base": "USD", "window_days": 90, "series": {"THB": [{"date": "2026-11-29"}]}},
        "gdp_growth": [{"iso": "THA"}],
        "malaysia_arrivals": [{"month": "2026-08"}],
        "singapore_hotel_stats": [{"series_key": "room_revenue"}],
    }
    (tmp_path / "asean-stats-last.json").write_text(json.dumps(cached), encoding="utf-8")
    _patch_all_empty(monkeypatch)
    monkeypatch.setattr(asean_stats, "fetch_gdp_growth", lambda *args, **kwargs: [{"iso": "IDN", "actual_latest_pct": 5.11}])

    result = asean_stats.fetch_asean_official_stats(NOW)

    assert result["gdp_growth"] == [{"iso": "IDN", "actual_latest_pct": 5.11}]
    assert result["policy_rates"] == cached["policy_rates"]
    assert result["fx_history"] == cached["fx_history"]
    assert result["malaysia_arrivals"] == cached["malaysia_arrivals"]


def _patch_macro_sources(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(macro.config, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(macro.industry, "load_taxonomy", lambda: {"countries": [{"currency": "THB", "iso": "THA", "name_zh": "泰国"}]})
    monkeypatch.setattr(macro, "_fetch_rates", lambda now: ({"THB": 35.0, "CNY": 7.0}, {"THB": 34.0, "CNY": 7.0}))
    monkeypatch.setattr(macro, "_build_commodities", lambda now: [{"code": "BRENT", "name": "布伦特原油", "price": 73.4}])


def test_fetch_macro_merges_asean_fields_and_keeps_original_contract(monkeypatch, tmp_path) -> None:
    _patch_macro_sources(monkeypatch, tmp_path)
    stats = {
        "policy_rates": [{"iso": "IDN", "rate_pct": 5.75}],
        "fx_history": {"base": "USD", "window_days": 90, "series": {"IDR": [{"date": "2026-11-30"}]}},
        "gdp_growth": [{"iso": "IDN", "actual_latest_pct": 5.11}],
    }
    monkeypatch.setattr(macro.asean_stats, "fetch_asean_official_stats", lambda now=None: stats)

    result = macro.fetch_macro(NOW)

    assert result["asof"] == "2026-11-30T12:00:00Z"
    assert result["fx_base"] == "CNY"
    assert result["fx"] and result["fx"][0]["code"] in {"THB", "CNY"}
    assert result["commodities"][0]["code"] == "BRENT"
    assert result["policy_rates"] == stats["policy_rates"]
    assert result["fx_history"] == stats["fx_history"]
    assert result["gdp_growth"] == stats["gdp_growth"]


def test_fetch_macro_asean_failure_degrades_to_empty_fields(monkeypatch, tmp_path) -> None:
    _patch_macro_sources(monkeypatch, tmp_path)

    def raise_stats(now=None):
        raise RuntimeError("official stats unavailable")

    monkeypatch.setattr(macro.asean_stats, "fetch_asean_official_stats", raise_stats)
    result = macro.fetch_macro(NOW)

    assert result["fx"], "ASEAN 统计失败不应影响原有汇率层"
    assert result["commodities"][0]["price"] == 73.4
    assert result["policy_rates"] == []
    assert result["fx_history"] == {}
    assert result["gdp_growth"] == []
