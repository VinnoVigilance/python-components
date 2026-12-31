from copy import deepcopy
from types import SimpleNamespace

import pytest
import yaml
from scrapy.http import HtmlResponse, Response

from ingestion.crawler.models import CrawlerTask
from ingestion.crawler.spiders.savedHtmlSpider import SavedHtmlSpider
from ingestion.crawler.storage import CrawlerStorage
from pipelines.watchlistConfigs import WATCHLIST_CONFIGS
from scripts.watchlist import backfill_pdic_board as backfill


pytestmark = pytest.mark.unit
CODE = backfill.DATASET


@pytest.fixture
def settings():
    path = backfill.ROOT / WATCHLIST_CONFIGS[CODE]["source_config"]
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def test_discovers_all_boards_in_date_order(tmp_path, settings):
    listing = tmp_path / "listing.html"
    listing.write_text(
        '<a href="/later">PDIC Board of Directors as of July 19, 2022</a>'
        '<a href="/oldest">PDIC Board of Directors as of December 31, 2021</a>'
        '<a href="/earlier">PDIC Board of Directors as of June 29, 2022</a>',
        encoding="utf-8",
    )
    pages = backfill.discover_historical_pages(
        listing, "https://www.pdic.gov.ph/about-pdic", settings["backfill"]
    )
    assert [url for _, url in pages] == [
        "https://www.pdic.gov.ph/oldest",
        "https://www.pdic.gov.ph/earlier",
        "https://www.pdic.gov.ph/later",
    ]


def test_loads_each_board_before_acquiring_next(monkeypatch, tmp_path, settings):
    listing = tmp_path / "current.html"
    listing.write_text("current", encoding="utf-8")
    events = []
    historical = [(None, "https://www.pdic.gov.ph/2021"),
                  (None, "https://www.pdic.gov.ph/2022")]
    monkeypatch.setattr(backfill, "require_empty_dataset", lambda: None)
    monkeypatch.setattr(backfill, "load_crawler_config", lambda _: settings)
    monkeypatch.setattr(backfill.watchlistFileService, "acquire_source_file", lambda *a: listing)
    monkeypatch.setattr(backfill, "discover_historical_pages", lambda *a: historical)

    class ImmediateExecutor:
        def __init__(self, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def submit(self, func, config, *args, **kwargs):
            events.append(("acquire", config["url"]))
            value = SimpleNamespace(records=[{"list": {"name": "A"}}])
            return SimpleNamespace(result=lambda: value)

    monkeypatch.setattr(backfill, "ProcessPoolExecutor", ImmediateExecutor)

    def load(dataset, acquisition):
        config = WATCHLIST_CONFIGS[dataset]
        events.append(("load", config["url"]))
        rule = next(r for r in config["preprocessing"]
                    if r.get("config", {}).get("output_field") == "source_page_url")
        assert rule["config"]["value"] == config["url"]
        return {"pipeline_result": "NORMALIZED"}

    monkeypatch.setattr(backfill, "run_watchlist_pipeline", load)
    current_url = WATCHLIST_CONFIGS[CODE]["url"]
    assert backfill.main(["--load"]) == 0
    assert events == [(operation, url) for url in
                      [historical[0][1], historical[1][1], current_url]
                      for operation in ("acquire", "load")]


def test_incomplete_board_is_not_loaded(monkeypatch, tmp_path, settings):
    listing = tmp_path / "board.html"
    listing.write_text("<html></html>", encoding="utf-8")
    result = SimpleNamespace(records=[{"detail_url": "https://example.test/a.pdf"}],
                             missing_details=[], broken_details=[])
    monkeypatch.setattr(backfill, "crawl", lambda task: result)
    with pytest.raises(ValueError, match="incomplete board"):
        backfill.acquire_board(WATCHLIST_CONFIGS[CODE], settings,
                               historical=False, listing=listing)


def test_historical_direct_pdf_uses_existing_parser(tmp_path, settings):
    settings = deepcopy(settings)
    settings["direct_pdf_details"] = True
    spider = SavedHtmlSpider(
        task=CrawlerTask(url="https://www.pdic.gov.ph/board", dataset_code=CODE),
        crawler_config=settings,
        storage=CrawlerStorage(dataset_code=CODE, base_dir=str(tmp_path)),
        records=[], expected_details=[],
    )
    payload = (backfill.ROOT / "test/fixtures/parsing/sec_advisory_text.pdf").read_bytes()
    url = "https://www.pdic.gov.ph/resume.pdf"
    response = Response(url=url, body=payload)
    records = list(spider.parse_pdf_detail(response, {"name": "A"}, "a", url))
    assert len(records) == 1
    assert records[0]["DocumentFileUrls"] == [url]
    assert records[0]["DocumentBodyText"].strip()


def test_historical_listing_routes_pdf_to_pdf_parser(tmp_path, settings):
    settings = deepcopy(settings)
    historical = settings["backfill"]
    settings["discovery"]["row_selector"] = historical["row_selector"]
    settings["discovery"]["detail_link_selector"] = historical["detail_link_selector"]
    settings["discovery"]["detail_link_attribute"] = historical["detail_link_attribute"]
    settings["direct_pdf_details"] = True
    spider = SavedHtmlSpider(
        task=CrawlerTask(url="https://www.pdic.gov.ph/board", dataset_code=CODE),
        crawler_config=settings,
        storage=CrawlerStorage(dataset_code=CODE, base_dir=str(tmp_path)),
        records=[], expected_details=[],
    )
    html = (b'<main><div><h3>Board of Directors until April 15, 2024</h3>'
            b'<div><p><strong><button data-profile-url="/resume.pdf">'
            b'Jane Doe</button></strong><br>MEMBER<br>Private Sector</p></div></div>'
            b'<h3>Board Audit Committee</h3><div><p><strong>Other Person</strong>'
            b'<br>MEMBER</p></div></main>')
    items = list(spider.parse(HtmlResponse(url="https://www.pdic.gov.ph/board",
                                          body=html, encoding="utf-8")))
    assert len(items) == 1
    assert items[0].url == "https://www.pdic.gov.ph/resume.pdf"
    assert items[0].callback == spider.parse_pdf_detail
    assert items[0].errback == spider.detail_failed

    # A linked PDF is required: an invalid document must not become a
    # successful list-only record.
    with pytest.raises(ValueError, match="not a PDF"):
        list(items[0].callback(Response(url=items[0].url, body=b"invalid"),
                               **items[0].cb_kwargs))
    assert spider.records == []


def test_placeholder_resume_is_accepted(tmp_path, settings, monkeypatch):
    settings = deepcopy(settings)
    settings["direct_pdf_details"] = True
    spider = SavedHtmlSpider(
        task=CrawlerTask(url="https://www.pdic.gov.ph/board", dataset_code=CODE),
        crawler_config=settings,
        storage=CrawlerStorage(dataset_code=CODE, base_dir=str(tmp_path)),
        records=[], expected_details=[],
    )
    monkeypatch.setattr(spider, "_save_and_parse_pdf", lambda *a, **k:
                        ("resume.pdf", [{"BodyText": "NO AVAILABLE RESUMÉ"}]))
    url = "https://www.pdic.gov.ph/placeholder.pdf"
    records = list(spider.parse_pdf_detail(Response(url=url, body=b"%PDF-placeholder"),
                                           {"name": "A"}, "a", url))
    assert records[0]["DocumentTexts"][0]["BodyText"] == "NO AVAILABLE RESUMÉ"
