"""Offline DOJ source contract checks using reduced public-page captures."""

from copy import deepcopy
from pathlib import Path
from unittest.mock import MagicMock

import pytest
import scrapy
import yaml
from lxml import html
from scrapy.http import HtmlResponse

from ingestion.crawler.models import CrawlerTask
from ingestion.crawler.spiders.mediaSpider import MediaSpider
from ingestion.crawler.storage import CrawlerStorage
from services.adverseMediaPipeline.mediaDiscoveryService import MediaDiscoveryService
from services.adverseMediaPipeline.mediaNormalizationService import MediaNormalizationService

pytestmark = pytest.mark.unit
ROOT = Path(__file__).resolve().parents[4]
FIXTURES = ROOT / "test/fixtures/media/doj_us"
DATASET = "DOJ_US_FRAUD_ENFORCEMENT_NEWS"
BASE = "https://www.justice.gov/fraud/fraud-enforcement-news"
NJ = "https://www.justice.gov/usao-nj/pr/new-york-woman-sentenced-fraudulently-obtaining-more-1000000"
CASES = [
    ("new-jersey", NJ, "26-267", "U.S. Attorney's Office, District of New Jersey", 1),
    ("justice-manual", "https://www.justice.gov/opa/pr/doj-revises-justice-manual-strengthen-false-claims-act-enforcement", "26-1081", "Office of Public Affairs", 2),
    ("ohio-partnership", "https://www.justice.gov/opa/pr/fraud-division-announces-federal-state-partnership-ohio-prosecute-fraud", "26-599", "Office of Public Affairs", 2),
    ("oregon-fraud", "https://www.justice.gov/opa/pr/oregon-payment-processing-broker-sentenced-14-million-dollar-wire-fraud-scheme", "26-815", "Office of Public Affairs", 3),
]


@pytest.fixture
def config():
    return yaml.safe_load((ROOT / "config/mediaSources.yaml").read_text(encoding="utf-8"))


@pytest.fixture
def source(config):
    return {**deepcopy(config["sources"][DATASET]), "dataset_code": DATASET}


@pytest.fixture(scope="module")
def normalizer():
    config = yaml.safe_load((ROOT / "config/mediaSources.yaml").read_text(encoding="utf-8"))
    return MediaNormalizationService(config.get("global", {}), {**config["sources"][DATASET], "dataset_code": DATASET})


def response(name, url=NJ, page_number=0):
    request = scrapy.Request(url, cb_kwargs={"page_number": page_number})
    return HtmlResponse(url, request=request, body=(FIXTURES / f"{name}.html").read_bytes(), encoding="utf-8")


def make_spider(source, monkeypatch, tmp_path, *, known=False, mode="INITIAL"):
    source["discovery"].update(source["discovery_by_mode"][mode])
    monkeypatch.setattr(
        "services.adverseMediaPipeline.mediaDiscoveryService.exists_by_record_key",
        lambda **kwargs: known(**kwargs) if callable(known) else known,
    )
    discovery = MediaDiscoveryService(None, 1, 2, source, mode == "INCREMENTAL",
                                      known_threshold=source["discovery"].get("threshold", 10))
    discovery.persist_pending_work = False
    task = CrawlerTask(url=BASE, dataset_code=DATASET, source_config=source)
    spider = MediaSpider(task, source, CrawlerStorage(dataset_code=DATASET, base_dir=str(tmp_path)), [], discovery)
    return spider, discovery


def empty_listing(page):
    url = BASE + f"?page={page}"
    request = scrapy.Request(url, cb_kwargs={"page_number": page})
    return HtmlResponse(url, request=request, encoding="utf-8", body=b'''<article class="content-type-landing-page">
        <h1 class="block-heading">Fraud Enforcement News</h1>
        <p>Your search conditions returned no results. Try refining your keyword and/or date range and try again.</p>
        </article>''')


@pytest.mark.parametrize("name,url,number,office,component_count", CASES)
def test_real_release_metadata_and_saved_mapping(source, normalizer, name, url, number, office, component_count):
    spider = MediaSpider(None, source, None, [], None)
    raw = spider._extract_record(response(name, url))
    final = normalizer.normalize(raw)
    assert raw["PressReleaseNumber"] == number
    assert len(raw["Components"]) == component_count
    assert final["Publisher"]["Name"] == office
    assert final["Content"]["Title"] == raw["Title"]
    assert final["Content"]["Subtitle"] == (raw["Summary"] or "")
    assert final["Content"]["BodyOriginalValue"] == raw["BodyOriginalValue"]
    assert "<p" not in final["Content"]["BodyText"]
    assert "\n\n" in final["Content"]["BodyText"]
    assert "Press Release Number:" not in final["Content"]["BodyText"]
    assert [(d["Type"], d["OriginalValue"]) for d in final["Dates"]] == [
        ("Published", raw["date.originalValue"]), ("Updated", raw["DateModified"]),
    ]
    assert [i["Value"] for i in final["Identifiers"]] == [raw["SourceRecordId"], number]
    assert final["Metadata"]["Topics"] == (raw["Topics"] or [])
    assert final["Metadata"]["Language"] == "en"
    assert raw["ComponentNames"] in final["Sources"][0]["Note"]


def test_optional_metadata_does_not_create_empty_dates_or_identifiers(source, normalizer):
    source["extraction"] = {key: value for key, value in source["extraction"].items()
                            if key not in {"DateModified", "UpdatedDateDisplay", "PressReleaseNumber", "ReleaseStatus", "ComponentNames"}}
    raw = MediaSpider(None, source, None, [], None)._extract_record(response("new-jersey"))
    final = normalizer.normalize(raw)
    assert [d["Type"] for d in final["Dates"]] == ["Published"]
    assert [i["Value"] for i in final["Identifiers"]] == [raw["SourceRecordId"]]
    assert not final["Sources"][0]["Note"]


@pytest.mark.parametrize("pdf_urls,include_component", [
    (None, True),
    (["https://www.justice.gov/media/123/dl"], True),
    (["https://www.justice.gov/example.PDF?download=1", "https://www.justice.gov/media/123/dl"], True),
    ([], False),
])
def test_post_normalized_core_urls_keep_links_without_attachments(source, normalizer, pdf_urls, include_component):
    raw = MediaSpider(None, source, None, [], None)._extract_record(response("new-jersey"))
    raw["PdfUrls"] = pdf_urls
    if not include_component:
        raw["ComponentUrls"] = []
        raw["ComponentNames"] = None
    # Old downloaded-document metadata must no longer populate DOJ attachments.
    raw["DocumentUrls"] = ["https://www.justice.gov/obsolete-download.pdf"]
    final = normalizer.normalize(raw)
    expected = [{"URLType": "Article", "URL": raw["SourceURL"]}]
    expected.extend({"URLType": "Related", "URL": url} for url in (pdf_urls or []))
    expected.extend({"URLType": "Related", "URL": url} for url in raw["ComponentUrls"])
    assert final["URLs"] == expected
    assert final["Attachments"] == []
    assert final["Content"]["BodyOriginalValue"] == raw["BodyOriginalValue"]
    assert "<p" not in final["Content"]["BodyText"]
    assert final["Publisher"]["Name"] == raw["PublishingOffice"]
    assert final["Metadata"]["Topics"] == raw["Topics"]
    assert raw["ReleaseStatus"] in final["Sources"][0]["Note"]
    assert [(date["Type"], date["FullDate"]) for date in final["Dates"]] == [
        ("Published", "2026-12-02"), ("Updated", "2026-12-02"),
    ]
    assert [identifier["Value"] for identifier in final["Identifiers"]] == [
        raw["SourceRecordId"], raw["PressReleaseNumber"],
    ]


def test_verification_page_is_not_an_article(source):
    spider = MediaSpider(None, source, None, [], None)
    with pytest.raises(ValueError):
        spider._extract_record(HtmlResponse(NJ, body=b"<h1>Verify you are human</h1>", encoding="utf-8"))


def test_source_uses_existing_http_path_without_document_downloads(source):
    acquisition = source["acquisition"]
    assert acquisition["fetch_strategy"] == "direct"
    assert acquisition["crawler_settings"]["impersonate"] == "chrome120"
    assert "detail_fetch_strategy" not in acquisition
    assert "detail_browser" not in source
    assert "document_download" not in source
    assert source["discovery"]["strategy"] == "list_detail"
    assert source["discovery"]["start_page"] == 0
    assert source["discovery"]["page_selector"]


@pytest.mark.parametrize("name,page,count", [
    ("listing-first", 0, 12),
    ("listing-page-3", 3, 12),
    ("listing-last", 209, 2),
])
def test_numbered_pagination_continues_after_every_nonempty_page(source, monkeypatch, tmp_path, name, page, count):
    spider, discovery = make_spider(source, monkeypatch, tmp_path)
    url = BASE if page == 0 else BASE + f"?page={page}"
    outputs = list(spider.parse_listing(response(name, url, page), page))
    details = [r for r in outputs if "record_key" in r.cb_kwargs]
    listings = [r for r in outputs if "record_key" not in r.cb_kwargs]
    assert len(details) == count
    assert all(r.callback == spider.parse_detail for r in details)
    assert [r.url for r in listings] == [BASE + f"?page={page + 1}"]
    assert listings[0].cb_kwargs == {"page_number": page + 1}
    assert not discovery.get_summary()["completed_safely"]


def test_short_final_listing_is_followed_by_successful_empty_page(source, monkeypatch, tmp_path):
    spider, discovery = make_spider(source, monkeypatch, tmp_path)
    outputs = list(spider.parse_listing(response("listing-last", BASE + "?page=209", 209), 209))
    next_request = outputs[-1]
    assert next_request.url == BASE + "?page=210"
    assert list(next_request.callback(empty_listing(210), **next_request.cb_kwargs)) == []
    assert discovery.discovery_failure_count == 0
    assert discovery.get_summary()["completed_safely"]


def test_empty_first_listing_is_incomplete(source, monkeypatch, tmp_path):
    spider, discovery = make_spider(source, monkeypatch, tmp_path)
    assert list(spider.parse_listing(empty_listing(0), 0)) == []
    assert discovery.stop_reason == "EMPTY_FIRST_LISTING_PAGE"
    assert not discovery.get_summary()["completed_safely"]


@pytest.mark.parametrize("page", [0, 3])
def test_verification_listing_is_queued_and_cannot_finish_safely(source, monkeypatch, tmp_path, page):
    spider, discovery = make_spider(source, monkeypatch, tmp_path)
    spider.persist_pending_work = True
    url = BASE + f"?page={page}"
    request = scrapy.Request(url, cb_kwargs={"page_number": page})
    challenge = HtmlResponse(url, request=request, body=b"<h1>Verification required</h1>", encoding="utf-8")
    failed, next_page = list(spider.parse_listing(challenge, page))
    assert failed["failed"] and failed["error_stage"] == "DISCOVERY"
    assert "page_selector" in failed["error"]
    assert failed["discovery_retry_item"]["page_number"] == page
    assert next_page.url == BASE + f"?page={page + 1}"
    from services.adverseMediaPipeline import mediaTodoService
    assert mediaTodoService.load_items(DATASET)[0]["index_file_url"] == url
    assert not discovery.get_summary()["completed_safely"]


def test_invalid_targeted_listing_retry_remains_pending_without_advancing(source, monkeypatch, tmp_path):
    spider, discovery = make_spider(source, monkeypatch, tmp_path)
    item = {"kind": "listing_page", "record_key": "listing:3", "index_file_url": BASE + "?page=3", "page_number": 3}
    request = scrapy.Request(item["index_file_url"], meta={"retry_listing_item": item})
    challenge = HtmlResponse(request.url, request=request, body=b"<h1>Verify</h1>", encoding="utf-8")
    [failed] = list(spider.retry_listing_page(challenge, item))
    assert failed["failed"]
    assert failed["discovery_retry_item"] == item
    assert not discovery.get_summary()["completed_safely"]


def test_sources_without_listing_guard_keep_existing_empty_page_behavior(source, monkeypatch, tmp_path):
    source["discovery"].pop("page_selector")
    spider, discovery = make_spider(source, monkeypatch, tmp_path)
    request = scrapy.Request(BASE + "?page=3", cb_kwargs={"page_number": 3})
    unguarded = HtmlResponse(request.url, request=request, body=b"<main></main>", encoding="utf-8")
    assert list(spider.parse_listing(unguarded, 3)) == []
    assert discovery.get_summary()["completed_safely"]


@pytest.mark.parametrize("mode,detail_count,known_count,continues", [
    ("INITIAL", 12, 12, True), ("INCREMENTAL", 0, 10, False),
])
def test_initial_refreshes_known_articles_but_incremental_stops_at_threshold(
        source, monkeypatch, tmp_path, mode, detail_count, known_count, continues):
    spider, discovery = make_spider(source, monkeypatch, tmp_path, known=True, mode=mode)
    outputs = list(spider.parse_listing(response("listing-first", BASE), 0))
    assert sum("record_key" in r.cb_kwargs for r in outputs) == detail_count
    listings = [r for r in outputs if "record_key" not in r.cb_kwargs]
    assert bool(listings) == continues
    assert discovery.known_count == known_count
    if not continues:
        assert discovery.stop_reason == "KNOWN_THRESHOLD_REACHED"
        assert discovery.get_summary()["completed_safely"]


def test_new_article_resets_known_streak_across_listing_pages(source, monkeypatch, tmp_path):
    states = iter([True] * 9 + [False] + [True] * 14)
    spider, discovery = make_spider(source, monkeypatch, tmp_path,
                                   known=lambda **kwargs: next(states), mode="INCREMENTAL")
    first = list(spider.parse_listing(response("listing-first", BASE), 0))
    assert sum("record_key" in r.cb_kwargs for r in first) == 1
    assert discovery.consecutive_known_records == 2
    assert first[-1].url == BASE + "?page=1"
    second = list(spider.parse_listing(response("listing-page-3", BASE + "?page=1", 1), 1))
    assert second == []
    assert discovery.new_count == 1
    assert discovery.known_count == 19
    assert discovery.stop_reason == "KNOWN_THRESHOLD_REACHED"


def test_incremental_without_known_articles_reaches_empty_end(source, monkeypatch, tmp_path):
    spider, discovery = make_spider(source, monkeypatch, tmp_path, mode="INCREMENTAL")
    for name, page in [("listing-first", 0), ("listing-last", 1)]:
        url = BASE if page == 0 else BASE + f"?page={page}"
        outputs = list(spider.parse_listing(response(name, url, page), page))
        assert outputs[-1].url == BASE + f"?page={page + 1}"
    assert list(spider.parse_listing(empty_listing(2), 2)) == []
    assert discovery.new_count == 14
    assert discovery.known_count == 0
    assert discovery.get_summary()["completed_safely"]


def test_pdf_links_are_selected_only_inside_release_body(source):
    tree = html.fromstring(response("new-jersey").text)
    body = tree.cssselect(".node-body .field_body")[0]
    for href in ["/example.PDF?download=1", "/media/123/dl", "/unrelated.html"]:
        body.append(html.fragment_fromstring(f'<a href="{href}">Document</a>'))
    tree.append(html.fragment_fromstring('<a href="/outside.pdf">Footer</a>'))
    raw = MediaSpider(None, source, None, [], None)._extract_record(
        HtmlResponse(NJ, body=html.tostring(tree), encoding="utf-8"))
    assert raw["PdfUrls"] == ["https://www.justice.gov/example.PDF?download=1", "https://www.justice.gov/media/123/dl"]


def test_http_article_saves_html_and_pdf_links_without_document_acquisition(source, monkeypatch, tmp_path):
    spider, _ = make_spider(source, monkeypatch, tmp_path)
    browser_fetcher = MagicMock(side_effect=AssertionError("DOJ must not launch browser acquisition"))
    monkeypatch.setattr("ingestion.crawler.spiders.savedHtmlMediaSpider.BrowserDetailFetcher", browser_fetcher)
    request, should_stop = spider._discover_detail(NJ)
    assert not should_stop
    tree = html.fromstring(response("new-jersey").text)
    tree.cssselect(".node-body .field_body")[0].append(
        html.fragment_fromstring('<a href="/media/123/dl">Charging document</a>'))
    article = HtmlResponse(NJ, request=request, body=html.tostring(tree), encoding="utf-8")
    kwargs = {**request.cb_kwargs, "discovery_retry_key": "retry-original"}
    [record] = list(request.callback(article, **kwargs))
    assert record["discovery_retry_key"] == "retry-original"
    assert Path(record["detail_file_path"]).is_file()
    assert "26-267" in Path(record["detail_file_path"]).read_text(encoding="utf-8")
    assert record["extracted"]["PressReleaseNumber"] == "26-267"
    assert record["extracted"]["PdfUrls"] == ["https://www.justice.gov/media/123/dl"]
    assert "DocumentFiles" not in record["extracted"]
    assert "DocumentUrls" not in record["extracted"]
    assert not record.get("attachment_manifest")
    assert not list(tmp_path.rglob("*.pdf"))
    assert len(spider.records) == 1
    browser_fetcher.assert_not_called()
