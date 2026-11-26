"""聚类与地理归属回归测试。"""

from __future__ import annotations

from hradar import TaxonomyView
from hradar.cluster import cluster_items, normalize_item
from hradar.industry import load_taxonomy


def test_title_country_takes_precedence_over_body_hq_city() -> None:
    view = TaxonomyView(load_taxonomy())
    items = [
        normalize_item(
            {
                "source_id": "hn",
                "source_name": "Hospitality Net",
                "tier": "T1",
                "title": "Hilton Expands Strategic Partnership with Sun Group in Vietnam",
                "summary": (
                    "Announced from Hilton's Asia-Pacific headquarters in Singapore, "
                    "the new agreement adds four hotels across Phu Quoc."
                ),
                "url": "https://www.hospitalitynet.org/news/12345.html",
                "published_at": "2026-11-26T01:00:00Z",
            }
        )
    ]
    clusters = cluster_items(items, view)
    assert len(clusters) == 1
    assert clusters[0]["country_iso"] == "VNM"
    assert clusters[0]["country_iso"] != "SGP"
