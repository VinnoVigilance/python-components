"""Offline transport regressions: browser lifetime, validation, and Scrapy pacing."""

import asyncio
import subprocess
import sys
import threading
from textwrap import dedent
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from scrapy import Request
from scrapy.exceptions import IgnoreRequest
from scrapy.settings import Settings
from twisted.internet.error import ConnectionLost

from ingestion.crawler.browserDownloadHandler import BrowserDownloadHandler

pytestmark = pytest.mark.unit
BASE = "https://newsinfo.inquirer.net"
CONFIG = {
    "allowed_origins": [BASE, "https://business.inquirer.net"],
    "max_consecutive_failures": 2,
    "pages": [
        {"url_pattern": r"/category/", "ready_selector": "article"},
        {"url_pattern": r"/[0-9]+/", "ready_selector": "p"},
    ],
}


@pytest.fixture
def transport(monkeypatch):
    engine = MagicMock()
    engine.timeoutSeconds = 45
    engine.navigate.return_value = True
    engine.executeScript.return_value = 200
    engine.waitForElement.return_value = True
    engine.getHtml.return_value = "<title>News</title><article><p>Story</p></article>"
    engine.navigate.side_effect = lambda url, **kw: setattr(engine, "current_url", url) or True
    engine.getCurrentUrl.side_effect = lambda: engine.current_url
    factory = MagicMock(return_value=engine)
    monkeypatch.setattr("ingestion.crawler.browserDownloadHandler.StealthBrowserEngine", factory)
    handler = BrowserDownloadHandler(SimpleNamespace(settings=Settings({"BROWSER_NAVIGATION": CONFIG})))
    yield handler, engine, factory
    if not handler.closed:
        asyncio.run(handler.close())


def test_one_browser_one_worker_across_hosts_and_shutdown(transport):
    handler, engine, factory = transport
    threads = []
    engine.__enter__.side_effect = lambda: threads.append(threading.get_ident())
    engine.__exit__.side_effect = lambda *args: threads.append(threading.get_ident())

    def navigate(url, **kw):
        threads.append(threading.get_ident())
        engine.current_url = url
        return True

    engine.navigate.side_effect = navigate

    async def run():
        for host in (BASE, "https://business.inquirer.net"):
            response = await handler.download_request(Request(host + "/123/story"))
            assert response.status == 200
            assert "browser_rendered" in response.flags
        await handler.close()
        await handler.close()
        with pytest.raises(IgnoreRequest, match="closed"):
            await handler.download_request(Request(BASE + "/123/story"))

    asyncio.run(run())
    factory.assert_called_once()
    engine.__exit__.assert_called_once()
    assert len(threads) == 4 and len(set(threads)) == 1
    assert threads[0] != threading.get_ident()


@pytest.mark.parametrize("url,options", [
    (BASE + "/123/story", {"method": "POST"}),
    (BASE + "/123/story", {"body": b"body"}),
    ("https://other.test/123/story", {}),
    (BASE + "/unconfigured", {}),
])
def test_rejected_requests_do_not_open_browser(transport, url, options):
    handler, _, factory = transport
    with pytest.raises(IgnoreRequest):
        asyncio.run(handler.download_request(Request(url, **options)))
    factory.assert_not_called()


@pytest.mark.parametrize("status", [403, 429, 503])
def test_http_errors_reach_retry_layer_even_without_ready_content(transport, status):
    handler, engine, _ = transport
    engine.executeScript.return_value = status
    engine.getHtml.return_value = "<title>Just a moment</title>"
    response = asyncio.run(handler.download_request(Request(BASE + "/123/story")))
    assert response.status == status
    engine.waitForElement.assert_not_called()
    assert handler.failures == 1


@pytest.mark.parametrize("failure", ["challenge", "missing_content", "redirect", "other_host"])
def test_invalid_success_documents_are_transport_failures(transport, failure):
    handler, engine, _ = transport
    if failure == "challenge":
        engine.getHtml.return_value = "<title>Just a moment</title><p>Wait</p>"
    elif failure == "missing_content":
        engine.getHtml.return_value = "<title>News</title>"
    else:
        engine.getCurrentUrl.side_effect = None
        engine.getCurrentUrl.return_value = BASE + "/category/news" if failure == "redirect" else "https://other.test/123/story"
    with pytest.raises(ConnectionLost):
        asyncio.run(handler.download_request(Request(BASE + "/123/story")))


def test_unknown_status_is_explicit_and_success_resets_failure_streak(transport):
    handler, engine, _ = transport
    handler.failures = 1
    engine.executeScript.return_value = 0
    response = asyncio.run(handler.download_request(Request(BASE + "/123/story")))
    assert "http_status_unavailable" in response.flags
    assert handler.failures == 0


def test_circuit_stops_navigation_without_reopening_browser(transport):
    handler, engine, factory = transport
    engine.executeScript.return_value = 429

    async def run():
        for _ in range(2):
            assert (await handler.download_request(Request(BASE + "/123/story"))).status == 429
        with pytest.raises(IgnoreRequest, match="circuit"):
            await handler.download_request(Request(BASE + "/123/story"))

    asyncio.run(run())
    assert engine.navigate.call_count == 2
    factory.assert_called_once()


def test_browser_downloads_use_real_scrapy_queue(tmp_path):
    # Fresh process isolates Scrapy's process-wide reactor; the browser alone is mocked.
    script = dedent('''
        import sys, time, threading
        from types import SimpleNamespace
        from unittest.mock import MagicMock, patch
        from scrapy.settings import Settings
        from ingestion.crawler.crawler import crawl_source
        from ingestion.crawler.models import CrawlerTask
        starts, threads = [], []
        engine = MagicMock()
        engine.timeoutSeconds = 5
        def navigate(url, **kw):
            starts.append(time.monotonic())
            threads.append(threading.get_ident())
            engine.current_url = url
            return True
        engine.navigate.side_effect = navigate
        engine.getCurrentUrl.side_effect = lambda: engine.current_url
        engine.executeScript.return_value = 200
        engine.getHtml.return_value = "<h1>Example</h1>"
        engine.waitForElement.return_value = True
        urls = [f"https://example.test/{i}" for i in range(3)]
        task = CrawlerTask(url=urls[0], source_name="TEST", list_name="BROWSER",
            download_dir=sys.argv[1],
            detail_items=[{"detail_url": u, "record_key": u} for u in urls],
            source_config={"acquisition": {"spider": "media", "fetch_strategy": "direct",
                "crawler_settings": {"transport": "browser", "download_delay": 0.3,
                    "randomize_download_delay": False, "retry_times": 0},
                "browser_navigation": {"allowed_origins": ["https://example.test"],
                    "pages": [{"url_pattern": "example", "ready_selector": "h1"}]}},
                "extraction": {"Title": {"selector": "h1"}}})
        with patch("ingestion.crawler.browserDownloadHandler.StealthBrowserEngine", return_value=engine) as factory, patch(
            "ingestion.crawler.crawler.get_project_settings",
            return_value=Settings({"TELNETCONSOLE_ENABLED": False})):
            result = crawl_source(task)
        assert len(starts) == 3, starts
        assert all(b-a >= 0.28 for a,b in zip(starts, starts[1:])), starts
        assert len(set(threads)) == 1
        factory.assert_called_once()
        engine.__exit__.assert_called_once()
        assert len(result.records) == 3
        assert all(r.get("extracted", {}).get("Title") == "Example" for r in result.records)
    ''')
    output = str(tmp_path)
    if sys.platform == "win32" and not output.startswith("\\\\?\\"):
        output = "\\\\?\\" + output
    result = subprocess.run([sys.executable, "-c", script, output], capture_output=True, text=True, timeout=40)
    assert result.returncode == 0, result.stdout + result.stderr
