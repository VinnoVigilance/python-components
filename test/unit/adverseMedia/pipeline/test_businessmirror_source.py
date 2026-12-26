"""Offline regression checks for the BusinessMirror source configuration."""

from pathlib import Path

import pytest
import yaml
from scrapy.http import HtmlResponse

from ingestion.crawler.spiders.mediaSpider import MediaSpider

pytestmark = pytest.mark.unit
ROOT = Path(__file__).resolve().parents[4]
ARTICLE_URL = "https://businessmirror.com.ph/2026/01/02/example/"


@pytest.fixture
def source():
    config = yaml.safe_load((ROOT / "config/mediaSources.yaml").read_text(encoding="utf-8"))
    return config["sources"]["BUSINESSMIRROR"]


def test_all_eight_requested_sections_use_paginated_collection(source):
    paths = ["news/nation", "news/world", "news/top-news", "business/companies",
             "business/banking-finance", "business/entrepreneur", "business/agri-commodities",
             "business/integrity-initiative"]
    assert source["discovery"]["archive_urls"] == [
        f"https://businessmirror.com.ph/category/{path}/" for path in paths]
    action = source["bypass_config"]["actions"][0]
    assert action["pagination_type"] == "next_link"
    assert action["next_selector"] == ".nav-links a.next"
    assert source["document_download"]["refetch_on_document_error"] is True


def test_dataset_code_drives_identity_and_saved_listing_name(source):
    assert source["dataset_code"] == "BUSINESSMIRROR"
    assert source["identity"]["record_key"]["fields"] == ["dataset_code", "SourceRecordId"]
    assert source["bypass_config"]["actions"][0]["filename_pattern"] == (
        "{dataset_code}_{timestamp}.html"
    )


def _article(source, content):
    html = ('<html><head><meta property="og:title" content="Example">'
            '<meta property="article:published_time" content="2026-01-02T00:00:00Z">'
            '</head><body><main><article><section class="entry-content">'
            f'{content}</section></article></main></body></html>')
    response = HtmlResponse(url=ARTICLE_URL, body=html.encode(), encoding="utf-8")
    spider = MediaSpider(task=None, source_config=source, storage=None, records=[], discovery_service=None)
    return spider, spider._extract_record(response)


@pytest.mark.parametrize("content,body,images", [
    ('<p>Article body</p><figure class="wp-block-image"><img data-pk-src="/photo.jpg"></figure>',
     "Article body", []),
    ('<figure class="wp-block-image"><img data-pk-src="/one.jpg"></figure>', "", ["/one.jpg"]),
    ('<figure class="wp-block-image"><img data-pk-src="/one.jpg"></figure>'
     '<figure class="wp-block-image"><img data-pk-src="/two.png"></figure>', "", ["/one.jpg", "/two.png"]),
])
def test_article_text_and_notice_images_are_selected(source, content, body, images):
    spider, fields = _article(source, content)
    assert (fields["BodyText"] or "").strip() == body
    assert (fields["NoticeImageUrls"] or []) == images
    result = {"extracted": fields}
    spider._prepare_document_download(result)
    assert fields["DocumentUrls"] == ["https://businessmirror.com.ph" + image for image in images]
    assert not fields["DocumentErrors"]


def test_image_only_article_without_image_is_recorded_as_failure(source):
    spider, fields = _article(source, "<div>unrelated element</div>")
    result = {"extracted": fields}
    spider._prepare_document_download(result)
    assert fields["DocumentErrors"]


def test_missing_lazy_image_attribute_is_not_silently_ignored(source):
    with pytest.raises(ValueError, match="data-pk-src"):
        _article(source, '<figure class="wp-block-image"><img src="/one.jpg"></figure>')
