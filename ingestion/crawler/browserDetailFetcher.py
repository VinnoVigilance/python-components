import logging
import random
import re
import time

from collections.abc import (
    Callable,
    Iterator,
)
from pathlib import Path
from typing import Any

from scrapy.http import HtmlResponse
from ingestion.apiCollector.pagination import read_path

from ingestion.bypassCollector.engines.stealthBrowserEngine import (
    StealthBrowserEngine,
)


logger = logging.getLogger(__name__)

PAGE_GAP_SECONDS = (2.0, 4.0)


class BrowserDetailFetcher:
    """
    Fetch detail pages sequentially using one
    stealth-browser session.

    Responsibilities:

    - Reuse an existing saved detail page.
    - Open one browser for all missing detail pages.
    - Navigate to each detail URL sequentially.
    - Wait for the configured selector.
    - Return an HtmlResponse.

    This class does not:

    - Extract source fields.
    - Build Watchlist or Media records.
    - Save records in the database.
    - Decide the output record structure.
    """

    def __init__(
        self,
        browser_config: dict[str, Any],
        storage_config: dict[str, Any] | None = None,
        cache_path_builder: (
            Callable[
                [dict[str, Any]],
                Path | None,
            ]
            | None
        ) = None,
        engine_factory: Callable[
            ...,
            Any,
        ] = StealthBrowserEngine,
        component_logger=None,
    ):
        self.browser_config = (
            browser_config or {}
        )

        self.storage_config = (
            storage_config or {}
        )

        self.cache_path_builder = (
            cache_path_builder
        )

        self.engine_factory = (
            engine_factory
        )

        self.logger = (
            component_logger
            or logger
        )

        self._engine = None

    def fetch(
        self,
        pending_details: list[
            dict[str, Any]
        ],
        *,
        require_live_page: bool = False,
    ) -> Iterator[
        tuple[
            dict[str, Any],
            HtmlResponse | None,
        ]
    ]:
        """
        Yield each original detail item together
        with its loaded HtmlResponse.
        """

        timeout_seconds = int(
            self.browser_config.get(
                "timeout_seconds",
                90,
            )
        )

        wait_selector = (
            self.browser_config.get(
                "wait_selector"
            )
        )

        reuse_saved_pages = bool(
            self.storage_config.get(
                "reuse_saved_detail_pages",
                True,
            )
        )

        minimum_saved_size = int(
            self.storage_config.get(
                "minimum_detail_size_bytes",
                1000,
            )
        )

        try:
            for index, item in enumerate(
                pending_details,
                start=1,
            ):
                detail_url = item.get(
                    "detail_url"
                )
                error_category = "BROWSER_FETCH_FAILED"
                navigation_error = None

                try:
                    if not detail_url:
                        raise ValueError(
                            "detail_url is missing from "
                            "browser detail item."
                        )

                    self.logger.info(
                        "Processing browser detail "
                        "%s/%s: %s",
                        index,
                        len(pending_details),
                        detail_url,
                    )

                    cached_response = (
                        self._load_cached_response(
                            item=item,
                            detail_url=detail_url,
                            reuse_saved_pages=(
                                reuse_saved_pages and not require_live_page
                            ),
                            minimum_saved_size=(
                                minimum_saved_size
                            ),
                        )
                    )

                    if cached_response is not None and self._matches_content(cached_response, item):
                        yield (
                            item,
                            cached_response,
                        )

                        continue

                    if wait_selector and self._engine is not None:
                        time.sleep(
                            random.uniform(*PAGE_GAP_SECONDS)
                        )

                    engine = self._ensure_engine()

                    if not engine.navigate(
                        detail_url,
                        settle_seconds=(
                            0 if wait_selector else 5
                        ),
                    ):
                        navigation_error = getattr(engine, "last_navigation_error", None)
                        navigation_error_type = (navigation_error or {}).get("type", "")
                        error_category = {
                            "ChallengeNotSolvedError": "CHALLENGE_UNRESOLVED",
                            "SuccessCriteriaNotMetError": "CONTENT_CHECK_FAILED",
                            "TimeoutException": "NAVIGATION_TIMEOUT",
                            "TimeoutError": "NAVIGATION_TIMEOUT",
                        }.get(navigation_error_type, "NAVIGATION_FAILED")
                        raise RuntimeError(
                            "Detail page was not successfully read: "
                            f"{detail_url}; reason="
                            f"{(navigation_error or {}).get('message', 'navigation failed')}"
                        )

                    if (
                        wait_selector
                        and not engine.waitForElement(
                            wait_selector,
                            timeout_seconds,
                        )
                    ):
                        error_category = "CONTENT_NOT_READY"
                        raise RuntimeError(
                            "Detail page did not become "
                            f"ready: {detail_url}"
                        )

                    if wait_selector:
                        engine.waitForPageLoad(
                            timeout_seconds
                        )

                    html = engine.getHtml()

                    if not html:
                        error_category = "EMPTY_HTML"
                        raise RuntimeError(
                            "Detail page returned empty "
                            f"HTML: {detail_url}"
                        )

                    detail_response = HtmlResponse(
                        url=detail_url,
                        body=html.encode(
                            "utf-8"
                        ),
                        encoding="utf-8",
                    )

                    # Fragment navigation can initially expose the previous profile.
                    # Compare configured content with this item before yielding it.
                    deadline = time.monotonic() + timeout_seconds
                    while not self._matches_content(detail_response, item):
                        if time.monotonic() >= deadline:
                            error_category = "CONTENT_MISMATCH"
                            raise RuntimeError(f"Detail content does not match expected item: {detail_url}")
                        time.sleep(0.25)
                        detail_response = HtmlResponse(
                            url=detail_url, body=engine.getHtml().encode("utf-8"), encoding="utf-8")

                    yield (
                        item,
                        detail_response,
                    )

                except Exception as error:
                    self.logger.exception(
                        "Browser detail was not successfully read; "
                        "continuing with the next item. "
                        "url=%s error_category=%s",
                        detail_url,
                        error_category,
                    )

                    try:
                        self._close_engine()

                    except Exception:
                        self.logger.exception(
                            "Failed to close browser "
                            "after a detail error."
                        )

                    yield (
                        {
                            **item,
                            "fetch_error": str(error),
                            "fetch_error_type": (
                                (navigation_error or {}).get("type")
                                or type(error).__name__
                            ),
                            "fetch_error_category": error_category,
                        },
                        None,
                    )

        finally:
            self._close_engine()

    def _matches_content(self, response, item) -> bool:
        """Optionally match an HTML value against the current item's expected identity.

        This is declarative readiness for dynamic pages, not source extraction.
        The same check applies to cached and live HTML. Selectors remain static;
        item values are compared as text, never interpolated into executable code.
        """
        settings = self.browser_config.get("content_match")
        if not settings:
            return True
        expected = read_path(item, settings["expected_field"])
        if not expected:
            raise ValueError("Browser content_match expected field is empty")
        nodes = response.css(settings["selector"])
        attribute = settings.get("attribute")
        actual = [node.attrib.get(attribute, "") if attribute else node.xpath("string(.)").get()
                  for node in nodes]
        def normalize(value):
            value = " ".join(str(value).split()).casefold()
            return re.sub(r"[\W_]+", "", value) if settings.get("ignore_punctuation", False) else value
        expected = normalize(expected)
        mode = settings.get("match", "exact")
        if mode not in {"exact", "contains"}:
            raise ValueError("Browser content_match.match must be exact or contains")
        return any(expected == normalize(value) if mode == "exact" else expected in normalize(value)
                   for value in actual)

    def session_headers(self) -> dict[str, str]:
        """Return the browser session's User-Agent and cookies for plain HTTP downloads."""

        return self._ensure_engine().getSessionHeaders()

    def download_binary(self, url: str, *, page_url: str, timeout_seconds: int,
                        max_bytes: int) -> bytes:
        """Download a same-origin attachment through the currently cleared session."""
        payload, _ = self.download_document(
            url, page_url=page_url, timeout_seconds=timeout_seconds, max_bytes=max_bytes,
        )
        return payload

    def download_document(self, url: str, *, page_url: str, timeout_seconds: int,
                          max_bytes: int) -> tuple[bytes, dict]:
        """Keep response metadata for document validation and parser selection."""
        from ingestion.bypassCollector.browserBinaryDownload import fetch_browser_binary

        return fetch_browser_binary(
            self._ensure_engine(), url, page_url=page_url,
            timeout_seconds=timeout_seconds, max_bytes=max_bytes,
        )

    def _ensure_engine(self):
        """Start the shared browser session on first use."""

        if self._engine is not None:
            return self._engine

        self.logger.info(
            "Starting detail browser."
        )

        engine = self.engine_factory(
            headless=(
                self.browser_config.get(
                    "headless",
                    False,
                )
            ),
            successCriteria=(
                self.browser_config.get(
                    "success_criteria",
                    [],
                )
            ),
            timeoutSeconds=int(
                self.browser_config.get(
                    "timeout_seconds",
                    90,
                )
            ),
            driverVersion=(
                self.browser_config.get(
                    "driver_version",
                    "mlatest",
                )
            ),
            binaryLocation=(
                self.browser_config.get(
                    "binary_location"
                )
            ),
            navigationMode=self.browser_config.get("navigation_mode", "safe_get"),
        )

        engine.__enter__()

        self._engine = engine

        return engine

    def _close_engine(self) -> None:
        """Close the shared browser session if it is open."""

        engine = self._engine
        self._engine = None

        if engine is not None:
            engine.__exit__(
                None,
                None,
                None,
            )

    def _load_cached_response(
        self,
        item: dict[str, Any],
        detail_url: str,
        reuse_saved_pages: bool,
        minimum_saved_size: int,
    ) -> HtmlResponse | None:
        """
        Return an HtmlResponse from an existing
        valid file, when cache reuse is enabled.
        """

        if not reuse_saved_pages:
            return None

        if self.cache_path_builder is None:
            return None

        cached_path = (
            self.cache_path_builder(
                item
            )
        )

        if cached_path is None:
            return None

        cached_path = Path(
            cached_path
        )

        if not cached_path.is_file():
            return None

        if (
            cached_path.stat().st_size
            < minimum_saved_size
        ):
            return None

        self.logger.info(
            "Reusing saved detail page: %s",
            cached_path,
        )

        return HtmlResponse(
            url=detail_url,
            body=cached_path.read_bytes(),
            encoding="utf-8",
        )
