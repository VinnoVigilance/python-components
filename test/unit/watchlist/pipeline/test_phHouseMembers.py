"""House listing names and required profile handling."""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import yaml
from scrapy.http import HtmlResponse

from ingestion.crawler.crawler import _find_missing_details
from ingestion.crawler.models import CrawlerTask
from ingestion.crawler.spiders.savedHtmlSpider import SavedHtmlSpider
from pipelines.watchlistConfigs import WATCHLIST_CONFIGS
from services.watchlistPipeline.watchlistNormalizationService import (
    create_normalization_engines,
    normalize_record,
)
from transforms.preProcessingEngine import PreProcessingEngine


pytestmark = pytest.mark.unit
ROOT = Path(__file__).resolve().parents[4]
DATASET_CODE = "PH_HOUSE_MEMBERS"
CONFIG = WATCHLIST_CONFIGS[DATASET_CODE]


@pytest.fixture(scope="module")
def engines():
    return create_normalization_engines(CONFIG, DATASET_CODE)


def test_listing_link_text_becomes_the_canonical_name(engines):
    config = yaml.safe_load((ROOT / CONFIG["source_config"]).read_text())
    storage = MagicMock()
    storage.save_detail_html.return_value = None
    spider = SavedHtmlSpider(
        task=CrawlerTask(
            url=CONFIG["url"],
            dataset_code=DATASET_CODE,
        ),
        crawler_config=config,
        storage=storage,
        records=[],
        expected_details=[],
    )
    profile_url = f'{CONFIG["url"]}/view/I007'
    listing = HtmlResponse(
        url=CONFIG["url"],
        body=b"""
        <table id="membersListTable"><tbody><tr class="member-row">
            <td>Photo</td>
            <td><h6><a href="/house-members/view/I007">
                <span>Austria-Barzaga,</span> <strong>Jennifer</strong>
            </a></h6></td>
            <td>District</td>
            <td>Cavite, 4th District</td>
        </tr></tbody></table>
        """,
        encoding="utf-8",
    )
    profile = HtmlResponse(
        url=profile_url,
        body=b"""
        <div id="nav-border-top-committee"><table><tbody><tr>
            <td><a href="/committees/committee/view/0511">1. Ethics</a></td>
            <td><span class="hm-position">Member</span></td>
        </tr></tbody></table></div>
        """,
        encoding="utf-8",
    )
    with patch("ingestion.crawler.spiders.savedHtmlSpider.BrowserDetailFetcher") as fetcher:
        fetcher.return_value.fetch.side_effect = lambda items: [(item, profile) for item in items]
        record, = spider.parse(listing)

    assert record["list"]["full_name"] == "Austria-Barzaga, Jennifer"
    assert record["detail_url"] == profile_url
    committee, = record["detail"]["committee_memberships"]
    assert committee["committee_url"] == "https://www.congress.gov.ph/committees/committee/view/0511"

    processed, = PreProcessingEngine().preprocess([record], CONFIG["preprocessing"])
    canonical = normalize_record(processed, *engines, dataset_code=DATASET_CODE)
    assert canonical["EntityId"] == "I007"
    assert canonical["Names"][0]["Name"] == "Austria-Barzaga, Jennifer"
    assert canonical["Names"][0]["Search_Tokens"] == ["austria", "barzaga", "jennifer"]


def test_failed_browser_profile_remains_pending_for_retry():
    config = yaml.safe_load((ROOT / CONFIG["source_config"]).read_text())
    spider = SavedHtmlSpider(
        task=CrawlerTask(url=CONFIG["url"], dataset_code=DATASET_CODE),
        crawler_config=config, storage=MagicMock(), records=[], expected_details=[],
    )
    item = {
        "record_id": "K106",
        "detail_url": "https://www.congress.gov.ph/house-members/view/K106",
        "list_data": {"full_name": 'Abalos, JC "Jay" M.', "representing": "Party-list",
                      "district_or_party_list": "4Ps"},
    }
    failed = {**item, "fetch_error": "navigation timeout", "fetch_error_type": "TimeoutError",
              "fetch_error_category": "NAVIGATION_TIMEOUT"}
    spider._expect_detail(item["record_id"], item["detail_url"], item["list_data"])
    fetcher = MagicMock()
    fetcher.fetch.return_value = [(failed, None)]
    with patch("ingestion.crawler.spiders.savedHtmlSpider.BrowserDetailFetcher", return_value=fetcher):
        assert list(spider._fetch_browser_details([item])) == []

    assert spider.records == []
    expected_count, missing = _find_missing_details(spider.expected_details, spider.records)
    assert expected_count == 1
    assert len(missing) == 1
    assert missing[0]["record_id"] == "K106"
    assert missing[0]["list_data"] == item["list_data"]
    assert missing[0]["error"] == "navigation timeout"
    assert missing[0]["error_category"] == "NAVIGATION_TIMEOUT"
    assert missing[0]["permanent"] is False


def test_listing_name_remains_primary_when_profile_name_differs(engines):
    raw = {"source_record_id": "K106", "list": {"full_name": "Abalos, JC M."},
           "detail": {"profile_name": "Different, Profile Name"}, "attachments": []}
    processed, = PreProcessingEngine().preprocess([raw], CONFIG["preprocessing"])
    canonical = normalize_record(processed, *engines, dataset_code=DATASET_CODE)
    assert processed["last_name"] == "Abalos"
    assert canonical["Names"][0]["Name"] == "Abalos, JC M."
