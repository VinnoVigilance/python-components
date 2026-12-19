"""Manila Times extraction and mapping regression checks using offline HTML."""

from copy import deepcopy
from pathlib import Path

import pytest
import yaml
from scrapy.http import HtmlResponse

from ingestion.crawler.spiders.mediaSpider import MediaSpider
from services.adverseMediaPipeline.mediaNormalizationService import MediaNormalizationService


pytestmark = pytest.mark.unit
ROOT = Path(__file__).resolve().parents[4]
BASE = "https://www.manilatimes.net"


@pytest.fixture
def config():
    return yaml.safe_load((ROOT / "config/mediaSources.yaml").read_text(encoding="utf-8"))


@pytest.fixture
def source(config):
    return deepcopy(config["sources"]["MANILA_TIMES"])


def test_six_listing_groups_use_shared_pagination(source):
    assert source["enabled"] is True
    groups = source["discovery"]["groups"]
    assert {group["url"] for group in groups} == {
        f"{BASE}/{section}"
        for section in ("news", "regions", "business", "world", "supplements", "nation")
    }
    assert len(groups) == 6
    assert all(group["link_selector"] for group in groups)
    assert all(group["pagination"] == {
        "type": "next_link", "selector": ".paginatino-row-1 .active + a[href]"
    } for group in groups)


def test_quotation_and_attribution_survive_mapping_without_advertisement(config, source):
    url = f"{BASE}/2026/12/18/business/example/12345"
    page = HtmlResponse(url, encoding="utf-8", body="""<html><head>
        <title>Example</title><meta property="article:published_time" content="2026-12-18T10:00:00+08:00">
        <meta name="author" content="Example Reporter">
        </head><body><h1>Example article</h1>
        <div class="article-body-content paywall-content">
          <p>Opening paragraph.</p>
          <blockquote><p><em>“A quoted statement.”</em></p>
            <div class="mt-mobile-only"><div class="article-ad-seven article-ad">
              <span>Advertisement</span><p>Unwanted ad text.</p>
            </div></div>
          </blockquote>
          <p>Alice Example said this during the interview.</p>
          <div class="newsletter">Subscribe to our newsletter.</div>
          <p>Closing paragraph.</p>
        </div></body></html>""".encode("utf-8"))
    raw = MediaSpider(None, source, None, [], None)._extract_record(page)
    expected = (
        "Opening paragraph.\n\n“A quoted statement.”\n\n"
        "Alice Example said this during the interview.\n\nClosing paragraph."
    )
    assert raw["BodyText"] == expected
    assert raw["SourceRecordId"] == "12345"

    final = MediaNormalizationService(config.get("global", {}), source).normalize(raw)
    assert final["Content"]["BodyText"] == expected
    assert "Advertisement" not in final["Content"]["BodyText"]
    assert "newsletter" not in final["Content"]["BodyText"].lower()
