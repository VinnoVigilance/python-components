from pathlib import Path
from unittest.mock import MagicMock

import pytest
import yaml
from scrapy import Request
from scrapy.http import HtmlResponse

from ingestion.crawler.models import CrawlerTask
from ingestion.crawler.spiders.savedHtmlSpider import SavedHtmlSpider
from pipelines.watchlistConfigs import WATCHLIST_CONFIGS
from services.watchlistPipeline import watchlistFileService
from services.watchlistPipeline.watchlistNormalizationService import (
    create_normalization_engines, normalize_record,
)
from transforms.preProcessingEngine import PreProcessingEngine

CODE = "SSS_MANAGEMENT_DIRECTORY"
CONFIG = WATCHLIST_CONFIGS[CODE]


def parse_listing(body):
    path = Path(__file__).resolve().parents[4] / CONFIG["source_config"]
    spider = SavedHtmlSpider(
        task=CrawlerTask(url=CONFIG["url"], dataset_code=CODE),
        crawler_config=yaml.safe_load(path.read_text(encoding="utf-8")),
        storage=MagicMock(), records=[], expected_details=[],
    )
    return list(spider.parse(HtmlResponse(url=CONFIG["url"], body=body, encoding="utf-8")))


@pytest.mark.unit
def test_directory_groups_without_pdf_requests_and_maps_direct_lines():
    items = parse_listing(b"""
    <h2>SOCIAL SECURITY COMMISSION</h2>
    <table><tr><td>NAME</td><td>POSITION</td></tr>
    <tr><td><a href="/j.pdf">JANE DOE</a></td><td>Commissioner</td><td>-</td><td>(02) 8709-7198</td></tr>
    <tr><td>JOHN DOE</td><td>Member</td><td>-</td><td>(02) 8709-7198</td></tr></table>
    <table><tr><td>NAME</td><td>POSITION</td></tr>
    <tr><td><a href="/j.pdf">JANE DOE</a></td><td>President</td><td>CEO Office</td>
    <td>(02) 8000-0001 MAKATI<br>(02) 8000-0002 QC</td><td>(02) 8709-7198</td></tr></table>
    """)
    assert not any(isinstance(i, Request) for i in items)
    raw, plain = items
    assert plain["list"]["phones"] == []
    assert "detail_file_path" not in raw
    records = PreProcessingEngine().preprocess([raw, plain], CONFIG["preprocessing"])
    engines = create_normalization_engines(CONFIG, CODE)
    person, other = [normalize_record(r, *engines, dataset_code=CODE) for r in records]
    assert person["EntityId"].startswith("SSS-MANAGEMENT-")
    assert person["RiskCategory"]["RiskModelEnabled"] is False
    assert {"Type": "List", "Value": "SOE Associated Individuals"} in person["RiskCategory"]["Labels"]
    assert "SourceRecordId" not in person["Sources"][0]
    assert [(o["OccupationTitle"], o["Department"]) for o in person["Occupations"]] == [
        ("Commissioner", "SOCIAL SECURITY COMMISSION"), ("President", "CEO Office")
    ]
    assert [c["Value"] for c in person["Contacts"]] == ["(02) 8000-0001", "(02) 8000-0002"]
    assert person["Attachments"] == [{"Type": "Document", "URL": "https://www.sss.gov.ph/j.pdf"}]
    assert not person["Comments"] and not other["Attachments"]
    assert not other["Contacts"] and not other["Comments"]


@pytest.mark.unit
def test_retry_rebuilds_listing_instead_of_fetching_old_pdf(monkeypatch):
    held = {
        "source_file_path": "listing.html", "attempts": 1,
        "records": [{"detail": {"profile_text": "old"}}],
        "missing": [{"detail_url": "https://www.sss.gov.ph/old.pdf"}],
    }
    monkeypatch.setattr(watchlistFileService.jobStateRepository, "load_state",
                        lambda *_: held)
    crawl = MagicMock(return_value=MagicMock(
        records=[{"list": {"name": "Jane"}}], missing_details=[], broken_details=[]
    ))
    monkeypatch.setattr(watchlistFileService, "crawl", crawl)
    result = watchlistFileService.retry_held_crawl(CONFIG, CODE)
    assert not crawl.call_args.args[0].detail_items
    assert result.records == [{"list": {"name": "Jane"}}]
