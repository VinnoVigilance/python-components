"""Offline ATC metadata, document mapping, OCR and retry regression checks."""

from copy import deepcopy
from html import escape
import io
import json
from contextlib import redirect_stdout
from pathlib import Path

import pytest
import yaml
from scrapy.http import HtmlResponse

from ingestion.crawler.spiders.mediaSpider import MediaSpider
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


def test_prepared_html_exposes_metadata_and_all_document_links(settings, samples):
    _, source = settings
    sample = samples[0]
    second_pdf = "https://atc.gov.ph/wp-content/uploads/2026/10/annex.pdf"
    links = sample["PdfUrls"] + [second_pdf]
    html = (
        '<article data-atc-publication="true" '
        f'data-source-url="{escape(sample["SourceURL"])}" '
        f'data-source-record-id="{escape(sample["SourceRecordId"])}" '
        f'data-published="{escape(sample["date.originalValue"])}">'
        f'<h1 class="atc-title">{escape(sample["Title"])}</h1>'
        '<pre class="atc-original">&lt;p&gt;Original article&lt;/p&gt;</pre>'
        + ''.join(f'<a data-atc-pdf="true" href="{url}">PDF</a>' for url in links)
        + '</article>'
    )
    response = HtmlResponse(url=source["url"], body=html.encode(), encoding="utf-8")
    spider = MediaSpider(task=None, source_config=source, storage=None,
                         records=[], discovery_service=None)
    fields = spider._extract_identity_fields(response.css("article")[0])
    assert fields["Title"] == sample["Title"]
    assert fields["SourceURL"] == sample["SourceURL"]
    assert fields["date.originalValue"] == sample["date.originalValue"]
    assert spider._extract_field(response, source["extraction"]["PdfUrls"]) == links
    assert "Original article" in spider._extract_field(
        response, source["extraction"]["BodyOriginalValue"])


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


@pytest.mark.parametrize("stage", ["article", "download", "parse"])
def test_failed_publication_remains_pending_until_documents_succeed(settings, samples, stage):
    _, source = settings
    sample = deepcopy(samples[0])
    key = MediaIdentityService.generate_record_key(source, sample)
    record = {"record_key": key, "retry_listing": True, "extracted": sample}
    result = {"record_key": key, "status": "ACQUISITION_FAILED", "error": "Article unavailable"}
    if stage != "article":
        result = {"record_key": key, "status": "INSERTED", "document_errors": [
            {"url": sample["PdfUrls"][0], "stage": stage, "error": "Document unavailable"}]}
    mediaTodoService.update_items(DATASET, [record], [result])
    [pending] = mediaTodoService.load_items(DATASET)
    assert pending["kind"] == "list_only"
    assert pending["record_key"] == key
    mediaTodoService.update_items(DATASET, [record], [
        {"record_key": key, "status": "SKIPPED", "document_errors": []}])
    assert mediaTodoService.load_items(DATASET) == []
