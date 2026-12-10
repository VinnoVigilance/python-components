"""Inquirer article mapping and shared validation with offline HTML."""

from copy import deepcopy
from pathlib import Path
from unittest.mock import MagicMock

import pytest
import yaml
from scrapy.http import HtmlResponse

from ingestion.crawler.spiders.mediaSpider import MediaSpider
from services.adverseMediaPipeline.mediaNormalizationService import MediaNormalizationService

pytestmark = pytest.mark.unit
ROOT = Path(__file__).resolve().parents[4]
DATASET = "INQUIRER_NET"
BASE = "https://newsinfo.inquirer.net"


@pytest.fixture
def config():
    return yaml.safe_load((ROOT / "config/mediaSources.yaml").read_text(encoding="utf-8"))


@pytest.fixture
def source(config):
    return deepcopy(config["sources"][DATASET])


def article(url, *, bylines=True):
    authors = '<a href="/byline/alice">Alice Example</a><a href="/byline/bob">Bob Example</a>' if bylines else ""
    return HtmlResponse(url, encoding="utf-8", body=f'''<html><head>
        <meta property="og:title" content="Fraud charges filed">
        <meta property="article:published_time" content="Mon, 07 Dec 2026 00:15:00 PST">
        <meta name="author" content="Reuters">
        <meta name="description" content="An excerpt, not a generated summary">
        <meta property="og:image" content="https://example.test/photo.jpg">
        </head><body><div id="art_author">{authors}</div><div id="FOR_target_content">
        <p>Officials filed fraud charges.</p><h2>Investigation</h2>
        <p>READ: <a href="/other">Related story</a></p>
        <p>READ: <a href="/evidence">Evidence</a> remains part of the investigation.</p>
        <ul><li>Evidence item</li></ul><div>Advertisement</div></div></body></html>'''.encode())


@pytest.mark.parametrize("host", ["newsinfo", "business", "globalnation"])
@pytest.mark.parametrize("bylines", [True, False])
def test_article_mapping_for_all_hosts_keeps_body_authors_and_local_date(config, source, host, bylines):
    url = f"https://{host}.inquirer.net/12345/fraud-case"
    raw = MediaSpider(None, source, None, [], None)._extract_record(article(url, bylines=bylines))
    assert raw["Title"] == "Fraud charges filed"
    assert raw["SourceRecordId"] == f"{host}.inquirer.net/12345"
    assert raw["date.originalValue"] == "07 Dec 2026"
    assert "Related story" in raw["BodyText"]
    assert "Related story" not in raw["BodyTextPrepared"]
    assert "remains part of the investigation" in raw["BodyTextPrepared"]
    assert "Evidence item" in raw["BodyTextPrepared"]
    assert "Advertisement" not in raw["BodyText"]
    final = MediaNormalizationService(config.get("global", {}), source).normalize(raw)
    assert final["Content"]["BodyOriginalValue"] == raw["BodyText"]
    assert final["Content"]["BodyText"] == raw["BodyTextPrepared"]
    assert not final["Content"].get("Summary")
    assert [a["Name"] for a in final["Authors"]] == (["Alice Example", "Bob Example"] if bylines else ["Reuters"])
    assert final["Dates"][0]["OriginalValue"] == "07 Dec 2026"
    assert final["Publisher"]["Name"] == "INQUIRER.net"


def test_identity_ignores_slug_but_keeps_host(source):
    spider = MediaSpider(None, source, None, [], None)
    ids = [spider._extract_record(article(url))["SourceRecordId"] for url in [
        BASE + "/123/old-slug", BASE + "/123/new-slug",
        "https://business.inquirer.net/123/new-slug",
    ]]
    assert ids[0] == ids[1] != ids[2]


def test_source_uses_shared_listing_path_and_separate_run_modes(source):
    assert source["source_name"] == source["dataset_name"] == DATASET
    assert source["schedule"] == "daily"
    assert not source["enabled"] and not source["active"]
    archives = source["discovery"]["archive_urls"]
    assert len(archives) == len(set(archives)) == 7
    assert {url.split("/")[2] for url in archives} == {
        "newsinfo.inquirer.net", "business.inquirer.net", "globalnation.inquirer.net"}
    assert source["acquisition"]["fetch_strategy"] == "saved_html"
    assert source["acquisition"]["allow_partial_listings"]
    assert source["discovery"]["strategy"] == "list_detail"
    assert source["discovery"]["pagination"]["type"] == "none"
    assert source["bypass_config"]["actions"][-1]["page_attempts"] == 3
    assert source["discovery_by_mode"]["INITIAL"] == {
        "policy": "full_scan", "skip_known_details": False}
    assert source["discovery_by_mode"]["INCREMENTAL"] == {
        "policy": "stop_after_known", "skip_known_details": True, "threshold": 10}


def test_detail_identity_mismatch_is_failed_without_overwriting_discovery(source):
    spider = MediaSpider(None, source, MagicMock(), [], None)
    [record] = list(spider.parse_detail(article(BASE + "/999/redirected"),
        record_key="original", is_known=False, source_record_id="newsinfo.inquirer.net/123"))
    assert record["failed"]
    assert record["error_stage"] == "DETAIL_EXTRACTION"
    assert record["source_record_id"] == "newsinfo.inquirer.net/123"
    assert record["extracted"] is None
    spider.storage.save_detail_html.assert_called_once()


def test_matching_detail_identity_survives_slug_change(source):
    spider = MediaSpider(None, source, MagicMock(), [], None)
    [record] = list(spider.parse_detail(article(BASE + "/123/new-slug"),
        record_key="original", is_known=False, source_record_id="newsinfo.inquirer.net/123"))
    assert record["extracted"]["SourceRecordId"] == "newsinfo.inquirer.net/123"
    assert record["record_key"] == "original"
    assert not record.get("failed")


@pytest.mark.parametrize("url", [
    "https://user:secret@newsinfo.inquirer.net/123/story",
    "https://foreign.example/123/story",
    "http://newsinfo.inquirer.net/123/story",
])
def test_listing_group_rejects_credentials_and_foreign_origins(source, url):
    source["discovery"]["article_base_url"] = BASE
    spider = MediaSpider(None, source, None, [], None)
    with pytest.raises(ValueError, match="Unexpected article host"):
        spider._listing_group_url(url)
