"""Offline ATC metadata, document mapping, OCR and retry regression checks."""

from copy import deepcopy
from html import escape
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import MagicMock

import pytest
import yaml
from scrapy.http import HtmlResponse

from ingestion.crawler.spiders.mediaSpider import MediaSpider
from ingestion.crawler.spiders.savedHtmlMediaSpider import SavedHtmlMediaSpider
from ingestion.crawler.models import CrawlerTask
from ingestion.crawler.storage import CrawlerStorage
from parsing.pdfParser import PdfParser
from services.adverseMediaPipeline import mediaTodoService
from services.adverseMediaPipeline.mediaIdentityService import MediaIdentityService
from services.adverseMediaPipeline.mediaNormalizationService import MediaNormalizationService


pytestmark = pytest.mark.unit
ROOT = Path(__file__).resolve().parents[4]
DATASET = "ATC_PH_RESOLUTIONS"


@pytest.fixture(scope="module")
def settings():
    config = yaml.safe_load((ROOT / "config/mediaSources.yaml").read_text(encoding="utf-8"))
    return config["global"], config["sources"][DATASET]


@pytest.fixture(scope="module")
def samples():
    path = ROOT / "test/fixtures/media/ATC_PH_RESOLUTIONS_extracted_sample.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


@pytest.mark.parametrize("index", [0, 1], ids=["recent", "older"])
def test_workbook_preserves_publication_and_pdf_metadata(settings, samples, index):
    global_config, source = settings
    sample = samples[index]
    with redirect_stdout(io.StringIO()):
        # This fixture represents extracted output after PDF/OCR parsing, not
        # a portable manifest whose attachments must be parsed again.
        result = MediaNormalizationService(global_config, source).normalize(deepcopy(sample))

    assert result["Content"]["Title"] == sample["Title"]
    assert result["Content"]["BodyOriginalValue"] == sample["DocumentBodyText"]
    assert "ATC Resolution" in result["Content"]["BodyText"]
    assert "Saved ATC publication HTML" not in result["Content"]["BodyText"]
    assert result["Sources"][0]["SourceURL"] == sample["SourceURL"]
    assert result["Sources"][0]["SourceRecordId"] == sample["SourceRecordId"]
    assert result["Dates"][0]["OriginalValue"] == sample["date.originalValue"]
    assert result["Dates"][0]["FullDate"] == sample["date.originalValue"][:10]
    assert result["Dates"][0]["Type"] == "Published"
    assert result["Attachments"] == [
        {"Type": "Document", "URL": url} for url in sample["DocumentUrls"]
    ]
    assert result["URLs"] == [{"URLType": "Article", "URL": sample["SourceURL"]}]
    assert result["Identifiers"] == [
        {"Type": "Source Reference", "Value": sample["SourceRecordId"]}
    ]


@pytest.mark.parametrize("index", [0, 1], ids=["recent", "older"])
def test_listing_to_rendered_article_download_preserves_metadata(
        settings, samples, index, tmp_path, monkeypatch):
    _, source = settings
    sample = samples[index]
    second_pdf = "https://atc.gov.ph/wp-content/uploads/2026/10/annex.pdf"
    links = sample["PdfUrls"] + [second_pdf]
    listing = (
        '<article><ul class="wp-block-latest-posts__list"><li>'
        f'<a class="wp-block-latest-posts__post-title" href="{escape(sample["SourceURL"])}">'
        f'{escape(sample["Title"])}</a><time class="wp-block-latest-posts__post-date" '
        f'datetime="{escape(sample["date.originalValue"])}"></time></li></ul></article>'
    )
    article = '<html><body><article><div class="entry-content">Original article' + ''.join(
        f'<a download="" class="df-ui-btn df-ui-download df-icon-download" href="{url}">'
        'Download PDF File</a>' for url in links + links[:1]
    ) + '</div></article></body></html>'
    response = HtmlResponse(url=sample["SourceURL"], body=article.encode(), encoding="utf-8")
    discovery = MagicMock()
    discovery.build_record_key.side_effect = lambda fields: MediaIdentityService.generate_record_key(source, fields)
    discovery.check_record_key.return_value = (False, False)
    task = CrawlerTask(url=source["url"], source_name=source["source_name"],
                       list_name=DATASET, source_config=source)
    spider = SavedHtmlMediaSpider(
        task=task, source_config=source,
        storage=CrawlerStorage(source["source_name"], DATASET, base_dir=str(tmp_path)),
        records=[], discovery_service=discovery)
    pending = spider._discover_from_saved_listing(HtmlResponse(
        url=source["url"], body=listing.encode(), encoding="utf-8"))
    fetcher = MagicMock()
    fetcher.fetch.side_effect = lambda items: iter([(items[0], response)])
    fetcher.download_document.side_effect = lambda url, **kwargs: (
        b"%PDF-original", {"content_type": "application/pdf", "final_url": url},
    )
    factory = MagicMock(return_value=fetcher)
    monkeypatch.setattr("ingestion.crawler.spiders.savedHtmlMediaSpider.BrowserDetailFetcher", factory)
    [record] = list(spider._fetch_and_parse_details(pending))
    extracted = record["extracted"]
    assert extracted["SourceURL"] == sample["SourceURL"]
    assert extracted["SourceRecordId"] == sample["SourceRecordId"]
    assert extracted["Title"] == sample["Title"]
    assert extracted["date.originalValue"] == sample["date.originalValue"]
    assert extracted["PdfUrls"] == links
    assert extracted["DocumentUrls"] == links
    assert len(extracted["DocumentFiles"]) == 2
    assert [document["url"] for document in extracted["DocumentFiles"]] == links
    assert all(document["file_type"] == "pdf" for document in extracted["DocumentFiles"])
    assert fetcher.download_document.call_count == 2
    fetcher.download_binary.assert_not_called()
    assert record["attachment_manifest"] is True
    assert record["identity_fields"]["Title"] == sample["Title"]
    assert "Original article" in extracted["BodyOriginalValue"]
    assert factory.call_args.kwargs["browser_config"]["wait_selector"] == 'article a.df-ui-download[href]'
    assert all(action["action"] != "execute_js" for action in source["bypass_config"]["actions"])


def test_missing_rendered_pdf_link_is_a_retryable_article_failure(settings, samples, tmp_path):
    _, source = settings
    sample = samples[0]
    spider = MediaSpider(
        task=None, source_config=source,
        storage=CrawlerStorage(source["source_name"], DATASET, base_dir=str(tmp_path)),
        records=[], discovery_service=None)
    context = {name: sample[name] for name in ("Title", "date.originalValue")}
    [record] = list(spider.parse_detail(
        HtmlResponse(url=sample["SourceURL"], body=b"<html><article>No link</article></html>",
                     encoding="utf-8"),
        record_key="publication", is_known=False,
        source_record_id=sample["SourceRecordId"], identity_fields=context))
    assert record["failed"] is True
    mediaTodoService.update_items(DATASET, [record], [{"status": "ACQUISITION_FAILED"}])
    [pending] = mediaTodoService.load_items(DATASET)
    assert pending["kind"] == "fetch"
    assert pending["detail_url"] == sample["SourceURL"]
    assert pending["identity_fields"] == context


def test_identity_uses_original_url_identifier_despite_resolution_title(settings, samples):
    _, source = settings
    sample = samples[0]
    assert "no-86-2026" in sample["SourceRecordId"]
    assert "87 (2026)" in sample["Title"]
    renamed = {**sample, "Title": "Edited display title"}
    assert MediaIdentityService.generate_record_key(source, sample) == (
        MediaIdentityService.generate_record_key(source, renamed))


def test_empty_pages_receive_ocr_and_keep_native_page_order(settings, tmp_path, monkeypatch):
    _, source = settings
    path = tmp_path / "resolution.pdf"
    path.write_bytes(b"%PDF-fixture")
    parser = PdfParser()
    monkeypatch.setattr(parser, "_page_texts", lambda *args, **kwargs: ["Native page", ""])
    calls = []

    def recognize(pdf_path, fallback, page_numbers):
        calls.append(page_numbers)
        return {"_ocr": {"pages": [{"page_number": 2, "lines": [{"text": "OCR page"}]}]}}

    monkeypatch.setattr(parser, "_ocr_text_record", recognize)
    [record] = parser.parse(path, {"parser": source["document_download"]["parser"]})
    assert calls == [[2]]
    assert record["BodyText"] == "Native page\n\nOCR page"
    assert record["_ocr"]["pages"][0]["page_number"] == 2


def test_no_text_after_ocr_raises_and_retains_original(settings, tmp_path, monkeypatch):
    _, source = settings
    path = tmp_path / "resolution.pdf"
    original = b"%PDF-fixture"
    path.write_bytes(original)
    parser = PdfParser()
    monkeypatch.setattr(parser, "_page_texts", lambda *args, **kwargs: [""])
    monkeypatch.setattr(parser, "_ocr_text_record", lambda *args: {
        "_ocr": {"pages": [{"page_number": 1, "lines": []}]}})
    with pytest.raises(ValueError, match="returned no text"):
        parser.parse(path, {"parser": source["document_download"]["parser"]})
    assert path.read_bytes() == original


@pytest.mark.parametrize("stage", ["article", "download", "storage", "parse"])
def test_failed_publication_remains_pending_until_documents_succeed(settings, samples, stage, tmp_path):
    _, source = settings
    sample = deepcopy(samples[0])
    key = MediaIdentityService.generate_record_key(source, sample)
    context = {name: sample[name] for name in ("Title", "date.originalValue")}
    record = {"record_key": key, "extracted": sample,
              "source_record_id": sample["SourceRecordId"], "identity_fields": context}
    result = {"record_key": key, "status": "ACQUISITION_FAILED", "error": "Article unavailable"}
    if stage != "article":
        saved = tmp_path / "publication.json"
        saved.write_text("{}", encoding="utf-8")
        record["detail_file_path"] = str(saved)
        result = {"record_key": key, "status": "INSERTED", "document_errors": [
            {"url": sample["PdfUrls"][0], "stage": stage, "error": "Document unavailable"}]}
    mediaTodoService.update_items(DATASET, [record], [result])
    [pending] = mediaTodoService.load_items(DATASET)
    assert pending["kind"] == ("process" if stage == "parse" else "fetch")
    assert pending["record_key"] == key
    assert pending["identity_fields"] == context
    mediaTodoService.update_items(DATASET, [record], [
        {"record_key": key, "status": "SKIPPED", "document_errors": []}])
    assert mediaTodoService.load_items(DATASET) == []
