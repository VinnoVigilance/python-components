"""HTML browser navigation through Scrapy's normal downloader queue.

This is a downloader transport, not a spider or an extraction pipeline. Browser
operations (including shutdown) are serialized on the same worker thread.
"""

import asyncio
import re
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit

from scrapy.core.downloader.handlers.base import BaseDownloadHandler
from scrapy.exceptions import IgnoreRequest
from scrapy.http import HtmlResponse
from twisted.internet.error import ConnectionLost

from ingestion.bypassCollector.engines.stealthBrowserEngine import StealthBrowserEngine


class BrowserDownloadHandler(BaseDownloadHandler):
    # Do not allocate a worker until this transport actually receives a request.
    lazy = True

    def __init__(self, crawler):
        super().__init__(crawler)
        self.config = crawler.settings.getdict("BROWSER_NAVIGATION")
        self.origins = set(self.config["allowed_origins"])
        if not self.origins or any(
            self._origin(origin) != origin or urlsplit(origin).scheme not in {"http", "https"}
            for origin in self.origins
        ):
            raise ValueError("browser_navigation.allowed_origins requires exact HTTP(S) origins")
        self.rules = self.config["pages"]
        if not self.rules or any(not rule.get("url_pattern") or not rule.get("ready_selector")
                                 for rule in self.rules):
            raise ValueError("browser_navigation.pages requires URL patterns and ready selectors")
        self.rules = [(re.compile(rule["url_pattern"]), rule["ready_selector"])
                      for rule in self.rules]
        self.failure_limit = self.config.get("max_consecutive_failures", 5)
        if type(self.failure_limit) is not int or self.failure_limit < 1:
            raise ValueError("max_consecutive_failures must be a positive integer")
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="browser-navigation")
        self.engine = None
        self.failures = 0
        self.closed = False

    @staticmethod
    def _origin(url):
        parsed = urlsplit(url)
        return f"{parsed.scheme}://{parsed.netloc}"

    async def download_request(self, request):
        if self.closed:
            raise IgnoreRequest("Browser transport has closed")
        if request.method != "GET" or request.body:
            raise IgnoreRequest("Browser navigation supports bodyless HTML GET requests only")
        if self._origin(request.url) not in self.origins:
            raise IgnoreRequest("Browser request is outside the configured origins")
        selector = next((selector for pattern, selector in self.rules if pattern.search(request.url)), None)
        if not selector:
            raise IgnoreRequest("No browser page validation rule matches this URL")
        # Shield the worker operation from coroutine cancellation. Shutdown is
        # queued behind it on the same executor and never races a live driver.
        return await asyncio.shield(asyncio.get_running_loop().run_in_executor(
            self.executor, self._navigate, request, selector,
        ))

    def _navigate(self, request, selector):
        if self.failures >= self.failure_limit:
            raise IgnoreRequest("Browser circuit opened after consecutive navigation failures")
        try:
            if self.engine is None:
                engine = StealthBrowserEngine(
                    headless=self.config.get("headless", False),
                    timeoutSeconds=self.config.get("timeout_seconds", 90),
                    navigationMode="safe_get",
                )
                engine.__enter__()
                self.engine = engine
                # safe_get's body/challenge wait uses the wrapper timeout.
                engine._bot.DEFAULT_TIMEOUT = engine.timeoutSeconds
                engine.sb.driver.set_page_load_timeout(engine.timeoutSeconds)
            navigated = self.engine.navigate(request.url, settle_seconds=0)
            # Preserve observable HTTP errors before checking article selectors:
            # a 429/challenge page should reach the shared retry middleware.
            status = self.engine.executeScript(
                "return performance.getEntriesByType('navigation')[0]?.responseStatus || 0;"
            )
            observed_status = (int(status) if type(status) in (int, float)
                               and 100 <= status <= 599 else None)
            if not navigated and not (observed_status and observed_status >= 400):
                raise RuntimeError(f"Browser navigation failed: {self.engine.last_navigation_error}")
            url = self.engine.getCurrentUrl()
            if not url or self._origin(url) not in self.origins:
                raise RuntimeError("Browser navigation left the configured origins")
            if observed_status and observed_status >= 400:
                self.failures += 1
                return HtmlResponse(
                    url=url, status=observed_status,
                    body=(self.engine.getHtml() or "").encode("utf-8"), encoding="utf-8",
                    request=request, flags=["browser_rendered"],
                )
            # Do not accept an article redirecting to an archive (or vice versa).
            matching_selector = next((value for pattern, value in self.rules if pattern.search(url)), None)
            if matching_selector != selector:
                raise RuntimeError("Browser redirected to a different page type")
            if not self.engine.waitForElement(selector, self.config.get("timeout_seconds", 90)):
                raise RuntimeError("Expected page content did not become ready")
            html = self.engine.getHtml()
            if not html:
                raise RuntimeError("Browser returned empty HTML")
            response = HtmlResponse(url=url, body=html.encode("utf-8"), encoding="utf-8",
                                    request=request, flags=["browser_rendered"])
            title = " ".join(response.css("title::text").getall()).lower()
            if (not response.css(selector)
                    or any(text in title for text in ("just a moment", "verify you are human", "access denied"))):
                raise RuntimeError("Browser returned a challenge or invalid document")
            # Navigation Timing exposes real status on current Chrome. A missing
            # value is explicit; a structurally validated DOM is not a claim
            # that the server returned HTTP 200.
            if observed_status is not None:
                response = response.replace(status=observed_status)
            else:
                response.flags.append("http_status_unavailable")
            self.failures = 0
            return response
        except IgnoreRequest:
            raise
        except Exception as exc:
            self.failures += 1
            # ConnectionLost is already handled by Scrapy's bounded retry
            # middleware. Keep the same browser for retries; never restart it
            # once per failed page or per host.
            raise ConnectionLost(f"Browser download failed ({self.failures}/{self.failure_limit}): {exc}") from exc

    async def close(self):
        if self.closed:
            return
        self.closed = True
        try:
            await asyncio.shield(asyncio.get_running_loop().run_in_executor(self.executor, self._close_engine))
        finally:
            self.executor.shutdown(wait=False, cancel_futures=True)

    def _close_engine(self):
        if self.engine is not None:
            try:
                self.engine.__exit__(None, None, None)
            finally:
                self.engine = None
