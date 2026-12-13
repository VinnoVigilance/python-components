import asyncio
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
import scrapy
from scrapy.crawler import Crawler
from scrapy.http import HtmlResponse, Response
from scrapy.statscollectors import MemoryStatsCollector
from twisted.python.failure import Failure

from ingestion.crawler.spiders.mediaSpider import MediaSpider
from ingestion.crawler.storage import CrawlerStorage
from services.adverseMediaPipeline import mediaTodoService
from services.adverseMediaPipeline.mediaDiscoveryService import MediaDiscoveryService


pytestmark = pytest.mark.unit
URL = "https://regulator.example/publications"


@pytest.fixture
def make_spider(tmp_path, monkeypatch):
    def build(*, known=(), policy="full_scan", retry_items=()):
        config = {
            "source_name": "REGULATOR", "dataset_name": "PUBLICATIONS", "url": URL,
            "parser": {"type": "json"},
            "identity": {"record_key": {
                "fields": ["source_name", "dataset_name", "PublicationURL"],
            }},
            "discovery": {
                "strategy": "list_only", "policy": policy, "start_page": 0,
                "pagination": {
                    "type": "page_number", "url_pattern": URL + "?page={page}",
                    "max_consecutive_failures": 5, "page_selector": "main",
                    "page_pattern": "<h1>Publications</h1>", "empty_selector": ".empty",
                },
                "article": {"row_selector": "tr.publication", "fields": {
                    "PublicationURL": {"selector": "a.primary", "output": "attribute",
                                       "attribute": "href", "required": True},
                    "Title": {"selector": "a.primary", "required": True},
                    "SeeAlsoURLs": {"selector": "a.related", "output": "attribute",
                                    "attribute": "href", "multiple": True},
                }},
            },
            "document_download": {
                "required": True, "manifest": True, "failure_policy": "retain_metadata",
                "transport": "http", "url_fields": ["PublicationURL"],
                "types": ["pdf", "txt"],
                "parsers": {"pdf": {"type": "pdf"}, "txt": {"type": "txt"}},
            },
        }
        known_keys = {"REGULATOR|PUBLICATIONS|" + url for url in known}
        lookup = Mock(side_effect=lambda **kw: kw["record_key"] in known_keys)
        monkeypatch.setattr(
            "services.adverseMediaPipeline.mediaDiscoveryService.exists_by_record_key", lookup,
        )
        discovery = MediaDiscoveryService(None, 1, 2, config, policy == "stop_after_known", 5)
        storage = CrawlerStorage("REGULATOR", "PUBLICATIONS", str(tmp_path), detail_directory="")
        task = SimpleNamespace(url=URL, discovery_items=list(retry_items))
        spider = MediaSpider(task=task, source_config=config, storage=storage,
                             records=[], discovery_service=discovery)
        crawler = Crawler(MediaSpider, {"RETRY_TIMES": 3})
        crawler.stats = MemoryStatsCollector(crawler)
        spider._set_crawler(crawler)

        async def download(request):
            is_text = request.url.endswith(".txt")
            return Response(
                request.url, request=request,
                body=b"Original text\nSecond line" if is_text else b"%PDF-1.7\noriginal",
                headers={"Content-Type": "text/plain; charset=utf-8" if is_text else "application/pdf"},
            )

        crawler.engine = SimpleNamespace(download_async=AsyncMock(side_effect=download))
        return spider, lookup

    return build


def page(*urls):
    rows = "".join(
        f'<tr class="publication"><td><a class="primary" href="{url}">Order {index}</a>'
        '<a class="related" href="/supporting.pdf">Related</a></td></tr>'
        for index, url in enumerate(urls)
    )
    return f"<html><main><h1>Publications</h1><table><tbody>{rows}</tbody></table></main></html>"


def collect_page(spider, html, *, request=None, number=0):
    request = request or scrapy.Request(URL, cb_kwargs={"page_number": number})
    response = HtmlResponse(request.url, request=request, body=html.encode(), encoding="utf-8")

    async def collect():
        return [item async for item in spider.parse_row_listing(response, number)]

    return asyncio.run(collect())


def publications(results):
    return [item for item in results if isinstance(item, dict) and item.get("extracted")]


def requests(results):
    return [item for item in results if isinstance(item, scrapy.Request)]


def test_direct_start_and_numbered_pages_preserve_rows_and_primary_documents(make_spider):
    spider, _ = make_spider()

    async def start():
        return [item async for item in spider.start()]

    [initial] = asyncio.run(start())
    assert initial.url == URL
    assert initial.callback == spider.parse_row_listing
    assert initial.cb_kwargs == {"page_number": 0}
    first_url, second_url = "https://regulator.example/order.pdf", "https://regulator.example/order.txt"
    first = collect_page(spider, page(first_url), request=initial)
    [next_page] = requests(first)
    assert next_page.url == URL + "?page=1"
    assert next_page.callback == spider.parse_row_listing
    assert next_page.errback == spider.listing_failed
    assert not spider.discovery_service.reached_source_end
    second = collect_page(spider, page(second_url), request=next_page, number=1)
    assert requests(second)[0].url == URL + "?page=2"
    records = publications(first + second)
    assert len(records) == len(spider.seen_record_keys) == 2
    assert [r["extracted"]["DocumentFiles"][0]["file_type"] for r in records] == ["pdf", "txt"]
    assert records[1]["extracted"]["DocumentFiles"][0]["charset"] == "utf-8"
    assert all(r["attachment_manifest"] for r in records)
    for record in records:
        assert "<tr" in Path(record["detail_file_path"]).read_text(encoding="utf-8")
        assert record["extracted"]["SeeAlsoURLs"] == ["https://regulator.example/supporting.pdf"]
        assert Path(record["extracted"]["DocumentFiles"][0]["local_path"]).is_file()
    assert [c.args[0].url for c in spider.crawler.engine.download_async.await_args_list] == [first_url, second_url]
    assert len(list(spider.storage.base_path.glob("listings/*/*.html"))) == 2
    pending = mediaTodoService.load_items("PUBLICATIONS")
    assert len([item for item in pending if item.get("row_record_key")]) == 2
    assert spider.discovery_service.selected_detail_count == len(spider.records) == 4


def test_five_known_rows_stop_before_saving_rows_or_downloading_documents(make_spider):
    known = [f"https://regulator.example/{i}.pdf" for i in range(5)]
    spider, lookup = make_spider(known=known, policy="stop_after_known")

    results = collect_page(spider, page(*known, "https://regulator.example/unvisited.pdf"))

    assert publications(results) == requests(results) == []
    spider.crawler.engine.download_async.assert_not_awaited()
    assert lookup.call_count == spider.discovery_service.known_count == 5
    assert spider.discovery_service.stop_reason == "KNOWN_THRESHOLD_REACHED"
    assert not list(spider.storage.detail_path.glob("*.html"))
    assert all(not item.get("row_record_key") for item in mediaTodoService.load_items("PUBLICATIONS"))
    assert spider.discovery_service.selected_detail_count == len(spider.records) == 1


def test_new_row_resets_known_streak_and_only_new_document_is_downloaded(make_spider):
    known = [f"https://regulator.example/{i}.pdf" for i in range(7)]
    new = "https://regulator.example/new.txt"
    spider, lookup = make_spider(known=known, policy="stop_after_known")

    results = collect_page(spider, page(*known[:2], new, *known[2:], "https://regulator.example/later.pdf"))

    assert [r["extracted"]["PublicationURL"] for r in publications(results)] == [new]
    assert lookup.call_count == 8
    assert spider.discovery_service.new_count == 1
    assert spider.discovery_service.consecutive_known_records == 5
    assert requests(results) == []
    assert spider.crawler.engine.download_async.await_count == 1


def test_full_scan_keeps_known_rows_and_continues_pagination(make_spider):
    known = [f"https://regulator.example/{i}.pdf" for i in range(6)]
    spider, _ = make_spider(known=known)

    results = collect_page(spider, page(*known))

    assert len(publications(results)) == 6
    assert spider.crawler.engine.download_async.await_count == 6
    assert requests(results)[0].url == URL + "?page=1"


@pytest.mark.parametrize("retry", [False, True])
def test_valid_empty_notice_ends_source_and_acknowledges_page_retry(make_spider, retry):
    spider, _ = make_spider()
    item = {"kind": "listing_page", "record_key": "listing:" + URL,
            "index_file_url": URL, "page_number": 0}
    request = scrapy.Request(URL, meta={"retry_listing_item": item} if retry else {})

    results = collect_page(spider, '<main><h1>Publications</h1><p class="empty">No results</p></main>', request=request)

    assert requests(results) == publications(results) == []
    assert spider.discovery_service.reached_source_end
    assert spider.discovery_service.discovery_failure_count == 0
    assert spider.discovery_service.selected_detail_count == len(results) == int(retry)
    if retry:
        assert results == [{"record_key": item["record_key"], "discovery_retry_complete": True}]


@pytest.mark.parametrize("html", [
    "<html><h1>Service unavailable</h1></html>",
    "<main><h1>Publications</h1><table></table></main>",
    '<main><h1>Login</h1><p class="empty">No results</p></main>',
])
def test_invalid_listing_retries_three_times_then_queues_page_and_advances(make_spider, html):
    spider, _ = make_spider()
    request = scrapy.Request(URL, cb_kwargs={"page_number": 0})
    for expected in range(1, 4):
        [request] = collect_page(spider, html, request=request)
        assert request.url == URL
        assert request.meta["retry_times"] == expected
        assert not mediaTodoService.load_items("PUBLICATIONS")
    results = collect_page(spider, html, request=request)
    assert results[0]["failed"]
    assert requests(results)[0].url == URL + "?page=1"
    assert len(mediaTodoService.load_items("PUBLICATIONS")) == 1
    assert not spider.discovery_service.reached_source_end
    assert spider.crawler.stats.get_value("retry/count") == 3


def test_http_failure_reuses_same_retry_budget_and_outage_cutoff(make_spider):
    spider, _ = make_spider()
    request = scrapy.Request(URL, cb_kwargs={"page_number": 0})
    for expected in range(1, 4):
        failure = Failure(TimeoutError("timeout"))
        failure.request = request
        [request] = list(spider.listing_failed(failure))
        assert request.meta["retry_times"] == expected
    for number in range(5):
        failure = Failure(TimeoutError("timeout"))
        failure.request = request
        results = list(spider.listing_failed(failure))
        assert results[0]["failed"]
        if number < 4:
            [request] = requests(results)
            assert request.url == URL + f"?page={number + 1}"
            request.meta["retry_times"] = 3
        else:
            assert requests(results) == []
    assert spider.discovery_service.stop_reason == "LISTING_CONTINUATION_PENDING"
    assert not spider.discovery_service.reached_source_end
    assert len(mediaTodoService.load_items("PUBLICATIONS")) == 5
    assert spider.discovery_service.selected_detail_count == 5


@pytest.mark.parametrize("row_first", [False, True])
def test_overlapping_page_and_saved_row_retries_acquire_known_rows_once(make_spider, tmp_path, row_first):
    first, second = "https://regulator.example/first.pdf", "https://regulator.example/second.txt"
    row_path = tmp_path / "saved-row.html"
    row_path.write_text(page(first), encoding="utf-8")
    row_item = {"kind": "listing_page", "record_key": "REGULATOR|PUBLICATIONS|" + first,
                "row_record_key": "REGULATOR|PUBLICATIONS|" + first,
                "row_file_path": str(row_path), "index_file_url": URL, "page_number": 0}
    page_item = {"kind": "listing_page", "record_key": "listing:" + URL,
                 "index_file_url": URL, "page_number": 0}
    items = [row_item, page_item] if row_first else [page_item, row_item]
    spider, _ = make_spider(known=[first, second], policy="stop_after_known", retry_items=items)

    async def retry_all():
        results = []
        async for item in spider.start():
            if isinstance(item, scrapy.Request):
                response = HtmlResponse(item.url, request=item, body=page(first, second).encode(), encoding="utf-8")
                results.extend([record async for record in item.callback(response, **item.cb_kwargs)])
            else:
                results.append(item)
        return results

    results = asyncio.run(retry_all())
    assert sorted(r["extracted"]["PublicationURL"] for r in publications(results)) == sorted([first, second])
    assert spider.crawler.engine.download_async.await_count == 2
    assert requests(results) == []
    assert sum(bool(r.get("discovery_retry_complete")) for r in results) == 1
    assert spider.discovery_service.selected_detail_count == len(spider.records) == 3


def test_failed_attachment_retains_pending_row_and_does_not_block_sibling(make_spider):
    spider, _ = make_spider()
    successful_download = spider.crawler.engine.download_async.side_effect

    async def download(request):
        if request.url.endswith("bad.pdf"):
            raise TimeoutError("document unavailable")
        return await successful_download(request)

    spider.crawler.engine.download_async.side_effect = download
    results = collect_page(spider, page("https://regulator.example/bad.pdf", "https://regulator.example/good.txt"))
    bad, good = publications(results)
    assert bad["extracted"]["DocumentFiles"] == []
    assert bad["extracted"]["DocumentErrors"][0]["stage"] == "download"
    assert good["extracted"]["DocumentFiles"][0]["file_type"] == "txt"
    assert requests(results)[0].url == URL + "?page=1"
    assert bad["record_key"] in {item["record_key"] for item in mediaTodoService.load_items("PUBLICATIONS")}


def test_invalid_document_response_uses_crawler_retry_counter(make_spider):
    spider, _ = make_spider()

    async def invalid(request):
        return Response(request.url, request=request, body=b"<html>Error</html>",
                        headers={"Content-Type": "text/html"})

    spider.crawler.engine.download_async.side_effect = invalid
    [record] = publications(collect_page(spider, page("https://regulator.example/order.pdf")))
    assert spider.crawler.engine.download_async.await_count == 4
    assert spider.crawler.stats.get_value("retry/count") == 3
    assert record["extracted"]["DocumentFiles"] == []
    assert record["extracted"]["DocumentErrors"]


def test_missing_identity_keeps_page_pending_but_acquires_valid_sibling(make_spider):
    spider, _ = make_spider()
    html = page("https://regulator.example/good.pdf").replace(
        "<tbody>", '<tbody><tr class="publication"><td>Missing link</td></tr>',
    )
    results = collect_page(spider, html)
    assert len(publications(results)) == 1
    assert any(isinstance(r, dict) and r.get("failed") for r in results)
    assert not any(isinstance(r, dict) and r.get("discovery_retry_complete") for r in results)
    assert spider.discovery_service.identity_failure_count == 1
    assert requests(results)[0].url == URL + "?page=1"


def test_repeated_numbered_page_is_retried_instead_of_marked_complete(make_spider):
    spider, _ = make_spider()
    html = page("https://regulator.example/order.pdf")
    [next_page] = requests(collect_page(spider, html))
    [retry] = collect_page(spider, html, request=next_page, number=1)
    assert retry.url == next_page.url
    assert retry.meta["retry_times"] == 1
    assert spider.crawler.engine.download_async.await_count == 1
    assert not spider.discovery_service.reached_source_end


@pytest.mark.parametrize("payload,content_type,url", [
    (b"", "application/pdf", "/order.pdf"),
    (b"<html>Access denied</html>", "text/plain", "/order.txt"),
    (b"binary\x00content", "text/plain", "/order.txt"),
    (b"text", "application/octet-stream", "/order.pdf"),
])
def test_invalid_document_bytes_are_rejected(payload, content_type, url):
    with pytest.raises(ValueError):
        MediaSpider._validate_mixed_document(payload, {"content_type": content_type},
                                            ["pdf", "txt"], "https://regulator.example" + url)


def test_optional_page_limit_marks_incomplete_and_default_has_no_limit(make_spider):
    spider, _ = make_spider()
    assert spider._build_next_page_url(2000) == URL + "?page=2001"
    spider.discovery_config["pagination"]["max_pages"] = 2
    assert spider._build_next_page_url(0) == URL + "?page=1"
    assert spider._build_next_page_url(1) is None
    assert spider.discovery_service.stop_reason == "LISTING_PAGE_LIMIT_REACHED"
    assert not spider.discovery_service.reached_source_end
