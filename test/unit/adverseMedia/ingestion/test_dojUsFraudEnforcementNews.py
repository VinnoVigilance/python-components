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
from ingestion.crawler.spiders.savedHtmlMediaSpider import SavedHtmlMediaSpider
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
    return deepcopy(config["sources"][DATASET])


@pytest.fixture(scope="module")
def normalizer():
    config = yaml.safe_load((ROOT / "config/mediaSources.yaml").read_text(encoding="utf-8"))
    return MediaNormalizationService(config.get("global", {}), config["sources"][DATASET])


def response(name, url=NJ):
    return HtmlResponse(url, body=(FIXTURES / f"{name}.html").read_bytes(), encoding="utf-8")


def make_spider(source, monkeypatch, tmp_path, *, browser=False, known=False, mode="INITIAL"):
    source["discovery"].update(source["discovery_by_mode"][mode])
    monkeypatch.setattr(
        "services.adverseMediaPipeline.mediaDiscoveryService.exists_by_record_key",
        lambda **kwargs: known,
    )
    discovery = MediaDiscoveryService(None, 1, 2, source, mode == "INCREMENTAL")
    discovery.persist_pending_work = False
    task = CrawlerTask(url=BASE, source_name="DOJ_US", list_name=DATASET, source_config=source)
    cls = SavedHtmlMediaSpider if browser else MediaSpider
    spider = cls(task, source, CrawlerStorage("DOJ_US", DATASET, base_dir=str(tmp_path)), [], discovery)
    spider.group_known_stop = discovery.stop_after_known
    spider.group_stopped_early = False
    spider.parallel_html_listing_groups = False
    list(spider._start_listing_group(0))
    return spider, discovery


@pytest.mark.parametrize("name,url,number,office,component_count", CASES)
def test_real_release_metadata_and_saved_mapping(source, normalizer, name, url, number, office, component_count):
    spider = MediaSpider(None, source, None, [], None)
    raw = spider._extract_record(response(name, url))
    final = normalizer.normalize(raw)
    assert raw["PressReleaseNumber"] == number
    assert len(raw["Components"]) == component_count
    assert final["Publisher"]["Name"] == office
    assert final["Content"]["Title"] == raw["Title"]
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


def test_verification_page_is_not_an_article(source):
    spider = MediaSpider(None, source, None, [], None)
    with pytest.raises(ValueError):
        spider._extract_record(HtmlResponse(NJ, body=b"<h1>Verify you are human</h1>", encoding="utf-8"))


@pytest.mark.parametrize("name,page,count,next_page", [
    ("listing-first", "", 12, "?page=1"),
    ("listing-page-3", "?page=3", 12, "?page=4"),
    ("listing-last", "?page=209", 2, None),
])
def test_real_pagination_uses_next_and_only_finishes_at_end(source, monkeypatch, tmp_path, name, page, count, next_page):
    spider, discovery = make_spider(source, monkeypatch, tmp_path)
    outputs = list(spider.parse_html_listing_group(response(name, BASE + page), 0))
    details = [r for r in outputs if "record_key" in r.cb_kwargs]
    listings = [r for r in outputs if "record_key" not in r.cb_kwargs]
    assert len(details) == count
    assert [r.url for r in listings] == ([BASE + next_page] if next_page else [])
    assert discovery.get_summary()["completed_safely"] == (next_page is None)


def test_empty_valid_page_follows_next_but_challenge_cannot_finish_safely(source, monkeypatch, tmp_path):
    spider, discovery = make_spider(source, monkeypatch, tmp_path)
    tree = html.fromstring(response("listing-first", BASE).text)
    for node in tree.cssselect("article.news-content-listing"):
        node.getparent().remove(node)
    empty = HtmlResponse(BASE, body=html.tostring(tree), encoding="utf-8")
    [next_request] = list(spider.parse_html_listing_group(empty, 0))
    assert next_request.url == BASE + "?page=1"
    assert discovery.discovery_failure_count == 0
    challenge = HtmlResponse(next_request.url, body=b"<h1>Verify you are human</h1>", encoding="utf-8")
    list(spider.parse_html_listing_group(challenge, 0))
    assert not discovery.get_summary()["completed_safely"]
    assert discovery.discovery_failure_count == 1


@pytest.mark.parametrize("mode,detail_count", [("INITIAL", 12), ("INCREMENTAL", 0)])
def test_known_articles_do_not_stop_full_listing_scan(source, monkeypatch, tmp_path, mode, detail_count):
    spider, discovery = make_spider(source, monkeypatch, tmp_path, known=True, mode=mode)
    outputs = list(spider.parse_html_listing_group(response("listing-first", BASE), 0))
    assert sum("record_key" in r.cb_kwargs for r in outputs) == detail_count
    assert outputs[-1].url == BASE + "?page=1"
    assert discovery.known_count == 12


def test_http_listing_emits_article_requests_without_browser_batch(source, monkeypatch, tmp_path):
    spider, _ = make_spider(source, monkeypatch, tmp_path)
    browser_fetch = MagicMock(side_effect=AssertionError("Direct DOJ discovery must not fetch browser batches"))
    monkeypatch.setattr(SavedHtmlMediaSpider, "_fetch_and_parse_details", browser_fetch)

    outputs = list(spider.parse_html_listing_group(response("listing-first", BASE), 0))
    details = [request for request in outputs if "record_key" in request.cb_kwargs]
    listings = [request for request in outputs if "record_key" not in request.cb_kwargs]
    assert len(details) == 12
    assert all(request.callback == spider.parse_detail for request in details)
    assert [request.url for request in listings] == [BASE + "?page=1"]
    browser_fetch.assert_not_called()

@pytest.mark.parametrize("fail", [False, True])
def test_optional_pdf_manifest_preserves_article_on_download_failure(source, monkeypatch, tmp_path, fail):
    spider, _ = make_spider(source, monkeypatch, tmp_path, browser=True)
    spider.source_config["document_download"]["retry"] = 1
    raw = spider._extract_record(response("new-jersey"))
    raw["PdfUrls"] = ["/media/123/dl"]
    result = {"record_key": "doj-article", "detail_file_path": "article.html", "extracted": raw}
    fetcher = MagicMock()
    if fail:
        fetcher.download_binary.side_effect = RuntimeError("download unavailable")
    else:
        fetcher.download_binary.return_value = b"%PDF-controlled-test-payload"
    spider._download_documents(result, fetcher)
    assert result["attachment_manifest"]
    assert result["detail_file_path"] == "article.html"
    assert not result.get("failed")
    assert bool(raw["DocumentErrors"]) == fail
    assert bool(raw["DocumentFiles"]) != fail
    if not fail:
        assert Path(raw["DocumentFiles"][0]["local_path"]).read_bytes().startswith(b"%PDF-")


def test_pdf_links_are_selected_only_inside_release_body(source):
    tree = html.fromstring(response("new-jersey").text)
    body = tree.cssselect(".node-body .field_body")[0]
    for href in ["/example.PDF?download=1", "/media/123/dl", "/unrelated.html"]:
        body.append(html.fragment_fromstring(f'<a href="{href}">Document</a>'))
    tree.append(html.fragment_fromstring('<a href="/outside.pdf">Footer</a>'))
    raw = MediaSpider(None, source, None, [], None)._extract_record(
        HtmlResponse(NJ, body=html.tostring(tree), encoding="utf-8"))
    assert raw["PdfUrls"] == ["https://www.justice.gov/example.PDF?download=1", "https://www.justice.gov/media/123/dl"]


def test_browser_detail_saves_article_and_preserves_retry_identity(source, monkeypatch, tmp_path):
    spider, _ = make_spider(source, monkeypatch, tmp_path, browser=True)
    item = {"detail_url": NJ, "record_key": "doj-nj", "is_known": False,
            "source_record_id": NJ.removeprefix("https://www.justice.gov/"),
            "identity_fields": {}, "discovery_retry_key": "retry-original"}
    fetcher = MagicMock()
    fetcher.fetch.return_value = iter([(item, response("new-jersey"))])
    monkeypatch.setattr("ingestion.crawler.spiders.savedHtmlMediaSpider.BrowserDetailFetcher",
                        MagicMock(return_value=fetcher))
    [record] = list(spider._fetch_and_parse_details([item]))
    assert record["discovery_retry_key"] == "retry-original"
    assert record["attachment_manifest"]
    assert Path(record["detail_file_path"]).is_file()
    assert record["extracted"]["PressReleaseNumber"] == "26-267"
    assert record["extracted"]["DocumentFiles"] == []
    assert len(spider.records) == 1
