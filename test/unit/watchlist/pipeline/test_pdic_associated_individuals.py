from copy import deepcopy
from pathlib import Path
from unittest.mock import MagicMock

import pytest
import yaml
from scrapy.http import HtmlResponse

from ingestion.crawler.models import CrawlerTask
from ingestion.crawler.spiders.savedHtmlSpider import SavedHtmlSpider
from ingestion.crawler.storage import CrawlerStorage
from pipelines.watchlistConfigs import WATCHLIST_CONFIGS
from services.watchlistPipeline.watchlistFileService import finalize_document_snapshot


ROOT = Path(__file__).resolve().parents[4]
CODE = "PDIC_PH_ASSOCIATED_INDIVIDUALS"
CONFIG = WATCHLIST_CONFIGS[CODE]
pytestmark = pytest.mark.unit


@pytest.fixture
def spider(tmp_path):
    settings = yaml.safe_load((ROOT / CONFIG["source_config"]).read_text(encoding="utf-8"))
    return SavedHtmlSpider(
        task=CrawlerTask(url=CONFIG["url"], dataset_code=CODE),
        crawler_config=settings,
        storage=CrawlerStorage(dataset_code=CODE, base_dir=str(tmp_path)),
        records=[], expected_details=[],
    )


def test_optional_profile_keeps_listing_and_queues_linked_person(spider, monkeypatch):
    queued = []
    monkeypatch.setattr(spider, "_fetch_browser_details", lambda items: queued.extend(items) or iter(()))
    html = b'''<div class="about-pdic-cms-body"><p><strong>Board of Directors</strong></p>
      <p><strong>JANE DOE</strong><br/>Director<br/>Private Sector</p>
      <p><strong><a href="/profile#john">JOHN DOE</a></strong><br/>Director</p></div>'''
    records = list(spider.parse(HtmlResponse(url=CONFIG["url"], body=html, encoding="utf-8")))
    assert len(records) == 1
    assert records[0]["list"]["name"] == "JANE DOE"
    assert records[0]["list"]["description"] == "Private Sector"
    assert records[0]["source_record_id"]
    assert len(queued) == 1
    assert queued[0]["list_data"]["name"] == "JOHN DOE"


def test_linked_profile_downloads_and_parses_pdf(spider):
    payload = (ROOT / "test/fixtures/parsing/sec_advisory_text.pdf").read_bytes()
    fetcher = MagicMock()
    fetcher.download_document.return_value = (payload, {})
    record = {"detail_url": "https://example.test/profile", "detail": {"resume_url": "/resume.pdf"}}
    spider._enrich_detail_documents(record, fetcher)
    assert record["DocumentFileUrls"] == ["https://example.test/resume.pdf"]
    assert Path(record["DocumentFilePaths"][0]).read_bytes() == payload
    assert record["DocumentTexts"][0]["BodyText"].strip()
    assert record["DocumentFiles"][0]["file_hash"]


@pytest.mark.parametrize("resume", [None, "/missing.pdf"])
def test_linked_profile_requires_a_working_pdf(spider, resume):
    fetcher = MagicMock()
    fetcher.download_document.side_effect = OSError("unavailable")
    record = {"detail_url": "https://example.test/profile", "detail": {"resume_url": resume}}
    with pytest.raises(ValueError, match="Required document"):
        spider._enrich_detail_documents(record, fetcher)
    assert fetcher.download_document.call_count == (3 if resume else 0)


def test_snapshot_detects_pdf_replacement_at_same_url(tmp_path):
    listing = tmp_path / "listing.html"
    listing.write_text("<html><body>Board</body></html>", encoding="utf-8")
    record = {"source_record_id": "one", "detail": {},
              "DocumentFiles": [{"url": "https://example.test/a.pdf", "file_hash": "first"}]}
    config = {"minimum_record_count": 1}
    first = finalize_document_snapshot(listing, [record], config).read_bytes()
    changed = deepcopy(record)
    changed["DocumentFiles"][0]["file_hash"] = "second"
    second = finalize_document_snapshot(listing, [changed], config).read_bytes()
    assert first != second
    assert listing.read_text(encoding="utf-8") == "<html><body>Board</body></html>"
