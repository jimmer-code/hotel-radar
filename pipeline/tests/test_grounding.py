"""引文核验与取证：模型只能摘抄，不能编。用例来自 2026-11-30 审计的真实错误。"""

from __future__ import annotations

import json

import pytest

from hradar import TaxonomyView
from hradar.evidence_fetch import gather_evidence
from hradar.gnews import _parse_batch
from hradar.grounding import (
    filter_sentences, number_mentions, numbers_supported, quote_in, norm, verify_action, verify_facts, verify_field,
    verify_location, country_from_quotes,
)
from hradar.industry import load_taxonomy
from hradar.pipeline_stages.grounded import ground_signing, ground_story
from hradar.pipeline_stages.write import write_stories

BERTAM = (
    "The Bertam Penang Hotel, a Tribute Portfolio Hotel, has opened in Kepala Batas, Penang, Malaysia. "
    "The 282-room property, formerly Bertam Resort, opened on November 16 after a conversion by Marriott International."
)
CAMBODIA = (
    "Vietnam, China account for over half of tourist arrivals as Thai market collapses. "
    "Cambodia's Ministry of Tourism said the country received 5.1 million international visitors in the first ten months, "
    "with arrivals in Phnom Penh rising."
)


@pytest.fixture(scope="module")
def view() -> TaxonomyView:
    return TaxonomyView(load_taxonomy())


def cluster(text: str, title: str = "Bertam Penang Hotel opens", status: str = "full") -> dict:
    return {"cluster_id": "c01", "title": title, "summary": "", "evidence_status": status, "category": "signing",
            "items": [{"title": title, "summary": "", "full_text": text, "url": "https://example.com/a", "tier": "T1"}],
            "sources": [{"name": "Example", "tier": "T1", "title": title, "url": "https://example.com/a"}]}


def test_quote_must_appear_verbatim_after_normalisation() -> None:
    ev = norm(BERTAM)
    assert quote_in("The 282-room property, formerly Bertam Resort", ev)
    assert quote_in("“The Bertam Penang Hotel” ... has opened in Kepala Batas", norm(BERTAM.replace('"', "")))
    assert not quote_in("The 300-room property", ev)
    assert not quote_in("opened", ev)  # 过短的引文不算证据


@pytest.mark.parametrize("text, quote, ok", [
    ("设 282 间客房", "The 282-room property", True),
    ("设 300 间客房", "The 282-room property", False),
    ("11月16日开业", "opened on November 16", True),
    ("交易额约53亿泰铢", "a deal worth 5.3 billion baht", True),
    ("约6440万美元", "about US$64.4 million", True),
    ("富国岛新增四家酒店", "four new hotels on Phu Quoc", True),
    ("第三季度净利润增长6%", "third-quarter net profit rose 6%", True),
    ("2027年第二季度开业", "slated to open in Q2 2027", True),
    ("位于一线城市", "located in a tier-one city", True),  # 无量词的“一”不算数字
    ("在营酒店达1000家", "opened its 1,000th hotel in Greater China", True),  # 序数
    ("最低工资提高至2000林吉特", "raise the minimum wage to RM2,000 from February", True),  # 货币前缀
    ("最低工资提高至2000林吉特", "puts more money in pockets with RM2k minimum wage", True),
    ("最低工资提高至3000林吉特", "raise the minimum wage to RM2,000", False),
    ("动工25，000平方米扩建", "broken ground on a 25,000sq m (269,098sq ft) expansion", True),  # 单位紧跟数字
])
def test_numbers_must_be_supported_by_quote(text: str, quote: str, ok: bool) -> None:
    assert numbers_supported(text, [quote]) is ok


def test_number_mentions_keep_scaled_equivalents() -> None:
    assert {53.0, 5.3e9} in number_mentions("53亿泰铢")
    assert {2369.0} in number_mentions("合计 2,369 间")


def test_filter_sentences_drops_only_ungrounded_sentences() -> None:
    kept, dropped = filter_sentences("酒店设282间客房。投资额约3亿美元。原为 Bertam Resort。", ["The 282-room property"])
    assert kept == "酒店设282间客房。原为 Bertam Resort。"
    assert dropped == ["投资额约3亿美元。"]


def test_facts_without_quote_or_with_wrong_number_are_rejected() -> None:
    ok, bad = verify_facts([
        {"text": "酒店设282间客房", "quote": "The 282-room property", "src": "s1"},
        {"text": "客房数未披露", "quote": "room count was not disclosed", "src": "s1"},  # 原文里没有
        {"text": "酒店设300间客房", "quote": "The 282-room property", "src": "s1"},
        "旧格式字符串事实",
    ], norm(BERTAM))
    assert [f["text"] for f in ok] == ["酒店设282间客房"]
    assert [b["reason"] for b in bad] == ["引文不在原文中", "数字与引文不符", "无引文"]


def test_location_rejects_source_market_country(view: TaxonomyView) -> None:
    ev = norm(CAMBODIA)
    wrong = {"country_iso": "VNM", "city": None, "quote": "Vietnam, China account for over half of tourist arrivals"}
    right = {"country_iso": "KHM", "city": "金边", "city_source": "Phnom Penh",
             "quote": "Cambodia's Ministry of Tourism said the country received 5.1 million international visitors in the "
                      "first ten months, with arrivals in Phnom Penh rising"}
    assert verify_location(wrong, ev, view) == (None, None)
    assert verify_location(right, ev, view) == ("KHM", "金边")


def test_signing_fields_need_matching_quotes() -> None:
    ev = norm(BERTAM)
    assert verify_action({"value": "opening", "quote": "has opened in Kepala Batas, Penang"}, ev) == "opening"
    assert verify_action({"value": "acquisition", "quote": "has opened in Kepala Batas, Penang"}, ev) is None
    assert verify_field({"value": 282, "quote": "The 282-room property"}, ev, numeric=True) == 282
    assert verify_field({"value": 300, "quote": "The 282-room property"}, ev, numeric=True) is None
    assert verify_field({"value": "Bertam Resort", "quote": "formerly Bertam Resort"}, ev, name=True) == "Bertam Resort"
    assert verify_field({"value": "Sun Group", "quote": "formerly Bertam Resort"}, ev, name=True) is None


def test_ground_story_drops_unverifiable_story_and_deep_analysis_without_full_text(view: TaxonomyView) -> None:
    row = {"title": "槟城 Bertam 酒店开业", "summary": "x", "facts": [{"text": "客房数未披露", "quote": "not disclosed"}]}
    assert ground_story(cluster(BERTAM), row, view)[0] is None

    row = {"title": "槟城 The Bertam 开业，设282间客房", "summary": "酒店设282间客房。总投资约5亿令吉。",
           "facts": [{"text": "酒店设282间客房", "quote": "The 282-room property", "src": "s1"}],
           "location": {"country_iso": "MYS", "city": "槟城", "city_source": "Penang",
                        "quote": "has opened in Kepala Batas, Penang, Malaysia"},
           "groups": ["marriott", "hilton"], "deep_analysis": {"lede": "设282间客房。", "deal_structure": "翻牌改造。"}}
    out, report = ground_story(cluster(BERTAM, status="lead"), row, view)
    assert out["summary"] == "酒店设282间客房。" and "总投资约5亿令吉。" in report["dropped"]
    assert (out["country_iso"], out["city"]) == ("MYS", "槟城")
    assert out["groups"] == ["marriott"]  # 原文没出现希尔顿
    assert out["deep_analysis"] is None  # 只有线索时不写深读
    assert out["claims"][0]["url"] == "https://example.com/a"
    assert out["claims"][-1]["quote"] == "has opened in Kepala Batas, Penang, Malaysia"  # 地点引文也入 claims


def test_ground_signing_nulls_unquoted_fields_and_requires_action() -> None:
    c = cluster(BERTAM)
    fields, _ = ground_signing({"action": {"value": "opening", "quote": "has opened in Kepala Batas"},
                                "rooms": {"value": 282, "quote": "The 282-room property"},
                                "partner": {"value": "某业主", "quote": "an owner"},
                                "event_date": {"value": "2026-11-16", "quote": "opened on November 16"}}, c, [])
    assert fields["rooms"] == 282 and fields["partner"] is None and fields["event_date"] == "2026-11-16"
    assert ground_signing({"action": {"value": "opening", "quote": "a grand opening gala"}}, c, [])[0] is None


class FakeLLM:
    offline, concurrency = False, 1

    def __init__(self, payload: dict):
        self.payload = payload

    def chat_json(self, *args, **kwargs) -> dict:
        return self.payload


def test_write_stories_end_to_end_keeps_only_verified_content(view: TaxonomyView) -> None:
    good = cluster(BERTAM)
    good.update(cluster_id="c01", event_key="ev-1", importance=80, groups=["marriott"], brands=[], country_iso="MYS")
    stale = cluster(BERTAM, title="Old news")
    stale.update(cluster_id="c02", event_key="ev-2", stale_article=True)
    payload = {"stories": [{"id": "c01", "title": "槟城 The Bertam 酒店开业，设282间客房", "summary": "酒店设282间客房。",
                            "category": "signing", "groups": ["marriott"],
                            "facts": [{"text": "酒店设282间客房", "quote": "The 282-room property", "src": "s1"}],
                            "location": {"country_iso": "MYS", "city": "槟城", "city_source": "Penang",
                                         "quote": "has opened in Kepala Batas, Penang, Malaysia"}},
                           {"id": "c02", "title": "旧闻", "facts": [{"text": "x", "quote": "The 282-room property"}]}],
               "signings": [{"candidate_id": "c01", "action": {"value": "opening", "quote": "has opened in Kepala Batas"},
                             "rooms": {"value": 999, "quote": "The 282-room property"}}]}
    stories, signings = write_stories([good, stale], llm=FakeLLM(payload), taxonomy=view, edition_date="2026-11-30",
                                      prompt="test prompt")
    assert [s["title"] for s in stories] == ["槟城 The Bertam 酒店开业，设282间客房"]
    assert stories[0]["claims"][0]["quote"] == "The 282-room property"
    assert len(signings) == 1 and signings[0]["rooms"] is None  # 999 与引文不符：置空而不是正则去猜


def test_parse_batchexecute_response() -> None:
    inner = json.dumps(["garturlres", "https://www.example.com/story", 1])
    body = ")]}'\n\n" + json.dumps([["wrb.fr", "Fbv4je", inner, None, None, None, "0"], ["di", 42]])
    assert _parse_batch(body) == {"0": "https://www.example.com/story"}


def test_gather_evidence_offline_marks_lead_and_stale(tmp_path, monkeypatch) -> None:
    import hradar.evidence_fetch as ef

    monkeypatch.setattr(ef, "http_html", lambda url, timeout: "<html>" + url + "</html>")
    monkeypatch.setattr(ef, "extract_article", lambda html, url: (
        {"text": BERTAM * 3, "title": "Bertam Penang Hotel opens", "date": "2026-11-10"} if "a" in url
        else {"text": "short", "title": "", "date": None}))
    c1 = cluster("", title="Bertam Penang Hotel opens")
    c1["items"][0].pop("full_text")
    c2 = cluster("", title="Other story")
    c2["items"][0].update(url="https://example.com/b", full_text=None)
    stats = gather_evidence([c1, c2], edition_date="2026-11-30", state_dir=tmp_path, resolve=False)
    assert c1["evidence_status"] == "full" and c1["stale_article"] is True  # 原文 11-10 发布，距版次 20 天
    assert c2["evidence_status"] == "lead"
    assert stats["full"] == 1 and list((tmp_path / "evidence" / "2026-11-30").glob("*.json"))


def test_country_falls_back_to_single_country_named_in_verified_quotes(view: TaxonomyView) -> None:
    quotes = ["Jin Jiang Hotels Opens First Metropolo Jinjiang Hotels in Southeast Asia in Laos",
              "with Thailand a Market to Watch"]
    assert country_from_quotes(quotes, view) == "LAO"
    assert country_from_quotes(["Vietnam, China account for over half of tourist arrivals"], view) is None


def test_unsupported_title_clause_is_trimmed_not_replaced(view: TaxonomyView) -> None:
    text = "IHG has reached 1,000 open hotels in Greater China, with a pipeline of 600+ more and strong momentum."
    row = {"title": "洲际大中华区在营酒店达1000家，管道超600家，签约量增30%", "summary": "x",
           "facts": [{"text": "大中华区在营酒店达1000家", "quote": "IHG has reached 1,000 open hotels in Greater China"},
                     {"text": "管道超600家", "quote": "with a pipeline of 600+ more"}]}
    out, _ = ground_story(cluster(text, title="IHG reaches 1,000 hotels"), row, view)
    assert out["title"] == "洲际大中华区在营酒店达1000家，管道超600家"


def test_audit_flags_contradictions_and_missing_quotes(tmp_path) -> None:
    from hradar.audit import pick_sample, run_audit, statements
    from hradar.evidence_fetch import snapshot_name

    url = "https://example.com/a"
    snap_dir = tmp_path / "state" / "evidence" / "2026-12-02"
    snap_dir.mkdir(parents=True)
    (snap_dir / f"{snapshot_name(url)}.json").write_text(json.dumps({"url": url, "kind": "full", "text": BERTAM}))
    story = {"id": "st-1", "title": "槟城 The Bertam 开业，设282间客房", "summary": "酒店设282间客房。原为 Bertam Resort。",
             "key_facts": ["酒店设282间客房"], "sources": [{"url": url}],
             "claims": [{"text": "酒店设282间客房", "quote": "The 282-room property", "url": url},
                        {"text": "x", "quote": "this sentence is not in the source text", "url": url}]}
    edition = {"edition": "2026-12-02", "stories": [story, {"id": "old", "title": "旧格式"}],
               "signings_today": [{"story_id": "st-1", "rooms": 300, "action_label": "开业"}]}
    (tmp_path / "latest.json").write_text(json.dumps(edition, ensure_ascii=False))
    assert [s["id"] for s in pick_sample(edition)] == ["st-1"]  # 旧格式无 claims，不抽
    rows = statements(story, {**edition["signings_today"][0], "group_name": "集团待核实"})
    assert {"t", "s1", "s2", "k1", "g_rooms", "g_action_label"} <= {r["id"] for r in rows}
    assert "g_group_name" not in {r["id"] for r in rows}  # 占位值不送审

    class Judge(FakeLLM):
        def chat_json(self, system, user, **kwargs):
            return {"verdicts": [{"id": "g_rooms", "verdict": "contradicted", "note": "原文 282 间"}]}

    report = run_audit(tmp_path, tmp_path / "state", Judge({}))
    assert report["contradicted_or_quote_missing"] == 2  # 300 间 + 一条不在原文里的引文
    assert report["alert"] is True
    assert (tmp_path / "state" / "audit" / "2026-12-02.json").exists()
