from types import SimpleNamespace

import pytest
import scrapy
from scrapy.http import HtmlResponse

from ingestion.crawler.spiders.mediaSpider import MediaSpider
from services.adverseMediaPipeline.mediaDiscoveryService import MediaDiscoveryService
from services.adverseMediaPipeline import mediaTodoService

pytestmark = pytest.mark.unit


def spider_for():
    config = {
        "source_name": "SRC", "dataset_name": "DATA", "url": "https://example.test/news",
        "discovery": {"policy": "full_scan", "article": {"link_selector": "a.article"},
                      "pagination": {"type": "page_number", "url_pattern": "https://example.test/page/{page}"}},
    }
    discovery = MediaDiscoveryService(None, 1, 2, config, False)
    return MediaSpider(task=SimpleNamespace(url=config["url"]), source_config=config,
                       storage=None, records=[], discovery_service=discovery)


def failure_for(page, failures=0, retry_item=None):
    request = scrapy.Request(f"https://example.test/page/{page}", cb_kwargs={"page_number": page},
                             meta={"listing_failures": failures, **({"retry_listing_item": retry_item} if retry_item else {})})
    return SimpleNamespace(request=request, getErrorMessage=lambda: "timeout")


def test_listing_failure_is_saved_and_next_page_is_requested():
    spider = spider_for()
    spider.discovery_service.consecutive_known_records = 9
    failed, next_request = list(spider.listing_failed(failure_for(2001)))
    assert failed["discovery_retry_item"]["page_number"] == 2001
    assert next_request.url == "https://example.test/page/2002"
    assert next_request.errback == spider.listing_failed
    assert spider.discovery_service.consecutive_known_records == 0
    assert mediaTodoService.load_items("DATA")[0]["kind"] == "listing_page"


def test_outage_limit_keeps_unknown_tail_incomplete():
    spider = spider_for()
    results = list(spider.listing_failed(failure_for(2003, failures=2)))
    assert len(results) == 1
    assert spider.discovery_service.discovery_failure_count == 2
    assert spider.discovery_service.stop_reason == "LISTING_CONTINUATION_PENDING"


def test_targeted_retry_discovers_articles_without_requesting_later_pages(monkeypatch):
    spider = spider_for()
    discovery = spider.discovery_service
    monkeypatch.setattr(discovery, "build_record_key", lambda record: "article")
    monkeypatch.setattr(discovery, "check_record_key", lambda key: (False, False))
    item = {"kind": "listing_page", "record_key": "listing:2001",
            "index_file_url": "https://example.test/page/2001", "page_number": 2001}
    response = HtmlResponse(item["index_file_url"], body=b'<a class="article" href="/story">Story</a>', encoding="utf-8")
    results = list(spider.retry_listing_page(response, item))
    requests = [result for result in results if isinstance(result, scrapy.Request)]
    assert [request.url for request in requests] == ["https://example.test/story"]
    assert results[-1] == {"record_key": item["record_key"], "discovery_retry_complete": True}
    assert discovery.get_summary()["completed_safely"] is True


def test_targeted_retry_failure_does_not_continue_pagination():
    spider = spider_for()
    item = {"kind": "listing_page", "record_key": "listing:2001",
            "index_file_url": "https://example.test/page/2001", "page_number": 2001}
    results = list(spider.listing_failed(failure_for(2001, retry_item=item)))
    assert len(results) == 1
    assert results[0]["failed"] is True


def test_redirect_to_other_origin_does_not_complete_retry():
    spider = spider_for()
    item = {"record_key": "listing:2001", "index_file_url": "https://example.test/page/2001", "page_number": 2001}
    results = list(spider.retry_listing_page(HtmlResponse("https://other.test/login"), item))
    assert results[0]["failed"] is True
    assert not any(result.get("discovery_retry_complete") for result in results)
