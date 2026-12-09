import asyncio
import hashlib
from itertools import islice
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urljoin, urlparse

import scrapy

from scrapy.http import HtmlResponse

from ingestion.bypassCollector.engines.stealthBrowserEngine import (
    StealthBrowserEngine,
)
from ingestion.crawler.browserDetailFetcher import (
    BrowserDetailFetcher,
)
from ingestion.downloader.interface import download
from ingestion.downloader.models import DownloadTask
from ingestion.crawler.spiders.mediaSpider import (
    MediaSpider,
)


class SavedHtmlMediaSpider(MediaSpider):
    """
    Media Spider for saved listings or live HTTP listings with browser details.

    Flow:

        BypassCollector
            -> saves the listing HTML

        SavedHtmlMediaSpider
            -> reads the saved listing
            -> uses MediaSpider discovery logic
            -> checks known/new records
            -> applies consecutive-known threshold
            -> fetches detail pages through browser
            -> saves one HTML file per article
            -> returns Media-compatible records

    The listing HTML is not returned as a Media record.
    Only individual detail HTML files are returned.
    """

    name = "saved_html_media_spider"

    async def start(self):
        """Start saved listings, live HTTP listings, or pending article retries.

        Live listings delegate discovery to MediaSpider and route selected
        article requests through the existing browser batch processor.
        """

        acquisition = self.source_config.get("acquisition", {})
        if (acquisition.get("fetch_strategy", self.task.fetch_strategy) == "direct"
                and acquisition.get("detail_fetch_strategy") == "browser"):
            pending_details, listing_requests = [], []
            async for request in super().start():
                if isinstance(request, scrapy.Request) and "record_key" in request.cb_kwargs:
                    pending_details.append({"detail_url": request.url, **request.cb_kwargs})
                else:
                    listing_requests.append(request)
            if pending_details:
                results = await asyncio.to_thread(
                    lambda: list(self._fetch_and_parse_details(pending_details))
                )
                for result in results:
                    yield result
            for request in listing_requests:
                yield request
            return

        if self.task.detail_items and not self.task.saved_listing_files:
            pending_details = [
                {
                    "detail_url": item["detail_url"],
                    **self.detail_item_kwargs(item),
                }
                for item in self.task.detail_items
            ]

            detail_results = await asyncio.to_thread(
                lambda: list(
                    self._fetch_and_parse_details(
                        pending_details
                    )
                )
            )

            for result in detail_results:
                yield result
            return

        listing_files = self.task.saved_listing_files
        if not listing_files:
            if not self.task.source_file_path:
                raise ValueError(
                    "SavedHtmlMediaSpider requires source_file_path "
                    "or saved_listing_files."
                )
            listing_files = {self.task.url: self.task.source_file_path}

        list_only = self.discovery_config.get("strategy") == "list_only"
        pending_details = [
            {"detail_url": item["detail_url"], **self.detail_item_kwargs(item)}
            for item in self.task.detail_items or []
        ]
        for item in pending_details:
            self.seen_record_keys.add(item["record_key"])
            self.discovery_service.record_detail_selected()
            self.discovery_service.discovered_count += 1
            self.discovery_service.new_count += 1

        listing_pairs = listing_files.items() if isinstance(listing_files, dict) else listing_files
        scanned = 0
        for listing_url, file_path in listing_pairs:
            source_file = Path(file_path).resolve()
            if not source_file.is_file():
                raise FileNotFoundError(
                    f"Saved Media listing HTML was not found: {source_file}"
                )

            listing_response = HtmlResponse(
                url=listing_url,
                body=source_file.read_bytes(),
                encoding="utf-8",
            )

            if list_only:
                if self.source_config.get("document_download"):
                    first_record = len(self.records)
                    await asyncio.to_thread(self._collect_listing_rows, listing_response)
                    yield_from = islice(self.records, first_record, None)
                else:
                    yield_from = self.parse_list_rows(listing_response)
                for result in yield_from:
                    yield result
                continue

            saved_discovery = self.task.saved_listing_discovery.get(file_path)
            if saved_discovery is not None:
                for name in ("discovered_count", "known_count", "new_count"):
                    setattr(self.discovery_service, name,
                            getattr(self.discovery_service, name) + saved_discovery["summary"][name])
                for item in saved_discovery["detail_items"]:
                    if item["record_key"] in self.seen_record_keys:
                        continue
                    self.seen_record_keys.add(item["record_key"])
                    self.discovery_service.record_detail_selected()
                    pending_details.append(item)
            else:
                pending_details.extend(self._discover_from_saved_listing(listing_response))
            scanned += 1
            if (saved_discovery is None
                    and self.discovery_service.stop_reason == "KNOWN_THRESHOLD_REACHED"):
                break

        if list_only:
            return

        if self.task.saved_listing_discovery:
            summaries = [item["summary"] for item in self.task.saved_listing_discovery.values()]
            if any(item["stop_reason"] == "KNOWN_THRESHOLD_REACHED" for item in summaries):
                self.discovery_service.stop_reason = "KNOWN_THRESHOLD_REACHED"
                self.discovery_service.reached_source_end = False
            elif all(item["reached_source_end"] for item in summaries):
                self.discovery_service.mark_source_end()

        if (self.task.listing_segment_keys and scanned == len(listing_files)
                and not self.discovery_service.discovery_failure_count
                and not self.discovery_service.identity_failure_count):
            marker = {
                "record_key": self.task.listing_segment_keys[0],
                "discovery_retry_complete": True,
                "listing_segment_complete": self.task.listing_segment_keys,
                "expected_detail_keys": [item["record_key"] for item in pending_details],
            }
            self.discovery_service.record_detail_selected()
            self.records.append(marker)
            yield marker

        if not pending_details:
            self.logger.info(
                "No Media detail pages require download "
                "from the saved listing."
            )
            return

        self.logger.info(
            "Saved Media listing produced %s "
            "detail page(s).",
            len(pending_details),
        )
        acquisition = self.source_config.get("acquisition", {})
        if acquisition.get("detail_fetch_strategy") == "direct":
            self.logger.info(
                "Fetching %d article pages directly with Scrapy.",
                len(pending_details),
            )
            for item in pending_details:
                yield scrapy.Request(
                    url=item["detail_url"],
                    callback=self.parse_detail,
                    errback=self.detail_failed,
                    cb_kwargs={
                        "record_key": item["record_key"],
                        "is_known": item["is_known"],
                        "source_record_id": item["source_record_id"],
                        "identity_fields": item["identity_fields"],
                    },
                )
            return
        # SeleniumBase manages its own event loop. Running it directly in
        # Scrapy's asyncio loop causes an event-loop conflict. Move the whole
        # blocking batch to one worker thread. Details are still fetched
        # sequentially with one browser session (there is no per-item thread).
        detail_results = await asyncio.to_thread(
            lambda: list(
                self._fetch_and_parse_details(
                    pending_details
                )
            )
        )

        for result in detail_results:
            yield result

    async def parse_html_listing_group(self, response, index):
        """Keep HTTP pagination and fetch one page's selected articles in a browser.

        The crawler selects this path only for sequential HTML groups. Finish
        each batch in one worker before requesting the next listing, bounding
        memory and browser lifetime to one page. Discovery, identity, record
        storage and failed-item contracts remain owned by the existing paths.
        """
        pending_details = []
        listing_requests = []
        for output in super().parse_html_listing_group(response, index):
            if isinstance(output, scrapy.Request) and "record_key" in output.cb_kwargs:
                pending_details.append({"detail_url": output.url, **output.cb_kwargs})
            else:
                listing_requests.append(output)
        if pending_details:
            results = await asyncio.to_thread(
                lambda: list(self._fetch_and_parse_details(pending_details))
            )
            for result in results:
                yield result
        for request in listing_requests:
            yield request

    def _discover_from_saved_listing(
        self,
        response: HtmlResponse,
    ) -> list[dict]:
        """
        Reuse MediaSpider.parse_listing() for:

        - extracting article URLs
        - extracting SourceRecordId
        - building record_key
        - known/new database checks
        - duplicate-link filtering
        - consecutive-known stop condition

        MediaSpider normally converts each discovered
        article into a Scrapy Request. Here we capture
        those requests and fetch them with the shared
        browser instead.
        """

        start_page = int(
            self.discovery_config.get(
                "start_page",
                1,
            )
        )

        pending_details: list[dict] = []

        outputs = super().parse_listing(
            response=response,
            page_number=start_page,
        )

        for output in outputs:

            if not isinstance(
                output,
                scrapy.Request,
            ):
                continue

            callback_arguments = dict(
                output.cb_kwargs or {}
            )

            # Detail requests contain record_key and
            # is_known. A possible next-listing-page
            # request only contains page_number and
            # must not be treated as an article.
            if (
                "record_key"
                not in callback_arguments
                or "is_known"
                not in callback_arguments
            ):
                continue

            pending_details.append(
                {
                    "detail_url": output.url,

                    "record_key": (
                        callback_arguments[
                            "record_key"
                        ]
                    ),

                    "is_known": (
                        callback_arguments[
                            "is_known"
                        ]
                    ),

                    "source_record_id": (
                        callback_arguments.get(
                            "source_record_id"
                        )
                    ),

                    "identity_fields": (
                        callback_arguments.get(
                            "identity_fields"
                        )
                        or {}
                    ),
                }
            )

        return pending_details

    # Expose the existing parser for live-page discovery while preserving its
    # saved-listing entry point for current callers.
    discover_listing_page = _discover_from_saved_listing

    def _fetch_and_parse_details(
        self,
        pending_details: list[dict],
    ):
        """
        Fetch protected detail pages and pass each
        response to MediaSpider.parse_detail().

        MediaSpider.parse_detail():

        - saves one separate HTML file
        - extracts configured Media fields
        - creates detail_file_path
        - returns the contract expected by
          MediaAcquisitionService
        """

        if self.storage is None:
            raise ValueError(
                "Crawler storage is required for "
                "SavedHtmlMediaSpider."
            )

        browser_config = (
            self.source_config.get(
                "detail_browser",
                {},
            )
        )

        storage_config = dict(
            self.source_config.get(
                "storage",
                {},
            )
        )

        # Media should fetch the current page again
        # by default so content-hash versioning can
        # detect an updated article.
        #
        # A source can explicitly enable reuse if
        # necessary.
        storage_config.setdefault(
            "reuse_saved_detail_pages",
            False,
        )

        fetcher = BrowserDetailFetcher(
            browser_config=browser_config,
            storage_config=storage_config,

            cache_path_builder=(
                self._build_detail_cache_path
            ),

            engine_factory=(
                StealthBrowserEngine
            ),

            component_logger=self.logger,
        )

        for (
            item,
            detail_response,
        ) in fetcher.fetch(
            pending_details
        ):
            if detail_response is None:
                failed_record = self.failed_detail_record(
                    detail_url=item.get(
                        "detail_url"
                    ),
                    details=item,
                    error=item.get(
                        "fetch_error",
                        "Media detail fetch failed.",
                    ),
                    error_type=item.get(
                        "fetch_error_type",
                        "DetailFetchError",
                    ),
                )

                self.records.append(
                    failed_record
                )

                yield failed_record
                continue

            # Reuse the existing Media method.
            # This is the point where a separate
            # detail HTML file is saved.
            detail_results = super().parse_detail(
                response=detail_response,

                record_key=item[
                    "record_key"
                ],

                is_known=item[
                    "is_known"
                ],

                source_record_id=item.get(
                    "source_record_id"
                ),

                identity_fields=item.get(
                    "identity_fields"
                ),
                discovery_retry_key=item.get("discovery_retry_key"),
                prepare_record=lambda result: self._download_documents(
                    result=result, fetcher=fetcher),
            )

            yield from detail_results

    def _collect_listing_rows(self, response: HtmlResponse) -> None:
        """Complete optional attachments before the normal row flow buffers a record."""
        config = self.source_config["document_download"]
        if config.get("manifest") and (
                config.get("failure_policy") != "retain_metadata" or config.get("store_as_record_file")):
            raise ValueError("Listing manifests require retain_metadata and cannot replace the row with a document")
        fetcher = BrowserDetailFetcher(
            browser_config=self.source_config.get("detail_browser", {}),
            storage_config={"reuse_saved_detail_pages": False},
            component_logger=self.logger,
        )
        pages = None
        ready = None

        def prepare(result):
            nonlocal pages, ready
            result["retry_listing"] = True
            result["attachment_manifest"] = bool(config.get("manifest"))
            extracted = result["extracted"]
            self._download_documents(result=result, fetcher=fetcher, prepare_only=True)
            if not extracted["DocumentUrls"]:
                return
            if pages is None:
                pages = fetcher.fetch([{"detail_url": response.url}])
                _, ready = next(pages)
            if ready is None:
                error = "Document browser could not open the index"
                if config.get("failure_policy") == "retain_metadata":
                    extracted["DocumentErrors"].append({"stage": "download", "error": error})
                else:
                    self._mark_document_failure(result, error)
                return
            self._download_documents(result=result, fetcher=fetcher)

        try:
            for _ in self.parse_list_rows(response, prepare_record=prepare):
                pass
        finally:
            if pages is not None:
                pages.close()

    def _download_documents(
        self,
        result: dict,
        fetcher: BrowserDetailFetcher,
        *,
        prepare_only: bool = False,
    ) -> None:
        """Resolve/validate document links, then optionally download their files.

        Listing publications prepare links first so rows without documents do
        not start a browser. Both phases use the same URL and failure rules.
        """

        document_config = self.source_config.get(
            "document_download"
        )

        extracted = result.get("extracted")

        if not document_config or not extracted:
            return

        # Listing-only manifests are prepared and validated by
        # _collect_listing_rows; extend the contract to detail records here.
        if (document_config.get("manifest")
                and self.discovery_config.get("strategy") != "list_only"):
            if (document_config.get("failure_policy") != "retain_metadata"
                    or document_config.get("store_as_record_file")
                    or self.source_config.get("parser", {}).get("type") != "json"):
                raise ValueError(
                    "Document manifests require a JSON parser, retain_metadata, "
                    "and cannot replace the publication with a document"
                )
            # Use the existing durable attachment registration and portable raw
            # manifest for detail publications as well as listing-only rows.
            result["attachment_manifest"] = True

        document_urls = []

        for field_name in document_config.get(
            "url_fields",
            [],
        ):
            values = extracted.get(field_name)

            if not isinstance(values, list):
                values = [values]

            for value in values:
                if not value:
                    continue

                document_url = urljoin(
                    extracted["SourceURL"],
                    value,
                )

                if document_url not in document_urls:
                    document_urls.append(
                        document_url
                    )

        extracted["DocumentUrls"] = document_urls
        extracted["DocumentFilePaths"] = []
        retain_metadata = document_config.get("failure_policy") == "retain_metadata"
        if retain_metadata:
            extracted["DocumentFiles"] = []
            extracted.setdefault("DocumentErrors", [])
            original = extracted.get(document_config.get("original_url_field"))
            if original and not any(extracted.get(name) for name in document_config.get("url_fields", [])):
                error = {"url": original, "error": "Source document URL does not match the configured document format"}
                if error not in extracted["DocumentErrors"]:
                    extracted["DocumentErrors"].append(error)

        if not document_urls:
            if document_config.get("required", False):
                self._mark_document_failure(
                    result,
                    "No document URL found on the detail page.",
                )
            return

        if prepare_only:
            return

        file_name_id = self._build_file_name_id(
            record_key=result["record_key"],
        )

        for index, document_url in enumerate(
            document_urls
        ):
            suffix = PurePosixPath(
                unquote(urlparse(document_url).path)
            ).suffix.lower()

            try:
                if document_config.get("transport") == "browser":
                    cached = getattr(self, "_document_paths", {})
                    document_path = cached.get(document_url)
                    if not document_path:
                        attempts = document_config.get("retry", 3)
                        if type(attempts) is not int or attempts < 1:
                            raise ValueError("document_download.retry must be a positive integer")
                        for attempt in range(attempts):
                            try:
                                payload = fetcher.download_binary(
                                    document_url, page_url=extracted["SourceURL"],
                                    timeout_seconds=document_config.get("timeout_seconds", 900),
                                    max_bytes=document_config.get("max_size_bytes", 100_000_000),
                                )
                                if document_config.get("type") != "pdf" or not payload.startswith(b"%PDF-"):
                                    raise ValueError("Configured PDF attachment did not return PDF bytes")
                                break
                            except Exception:
                                if attempt == attempts - 1:
                                    raise
                                self.logger.warning("Retrying attachment %s (%s/%s)",
                                                    document_url, attempt + 2, attempts)
                        document_path = self.storage.save_detail_file(
                            hashlib.sha256(payload).hexdigest(), payload, "pdf")
                        cached[document_url] = document_path
                        self._document_paths = cached
                else:
                    document_path = download(
                        DownloadTask(
                            url=document_url,
                            source_name=self.task.source_name,
                            list_name=self.task.list_name,
                            download_dir=self.task.download_dir,
                            filename=f"{file_name_id}_{index}{suffix}",
                            headers=fetcher.session_headers(),
                            timeout=document_config.get("timeout_seconds", 30),
                            retry=document_config.get("retry", 3),
                        )
                    )

            except Exception as error:
                self.logger.exception(
                    "Media document download failed. url=%s",
                    document_url,
                )
                if retain_metadata:
                    extracted["DocumentErrors"].append({"url": document_url, "error": str(error)})
                    continue
                self._mark_document_failure(
                    result,
                    f"Document download failed: {document_url}",
                )
                return

            extracted["DocumentFilePaths"].append(
                document_path
            )
            if retain_metadata:
                extracted["DocumentFiles"].append({"url": document_url, "local_path": document_path})

        if extracted["DocumentFilePaths"] and document_config.get(
            "store_as_record_file",
            False,
        ):
            result["detail_file_path"] = (
                extracted["DocumentFilePaths"][0]
            )
            result["file_url"] = document_urls[0]

    @staticmethod
    def _mark_document_failure(
        result: dict,
        error: str,
    ) -> None:
        """Fail the record so it is retried on the next run instead of stored."""

        result.update(
            {
                "failed": True,
                "error": error,
                "error_stage": "DOCUMENT_FETCH",
                "error_type": "DocumentFetchError",
            }
        )

    def _build_detail_cache_path(
        self,
        item: dict,
    ) -> Path:
        """
        Build the same file path that
        MediaSpider.parse_detail() uses.

        This is only used when Media cache reuse
        is explicitly enabled.
        """

        file_name_id = (
            self._build_file_name_id(
                record_key=item[
                    "record_key"
                ],
            )
        )

        return (
            self.storage.detail_path
            / f"{file_name_id}.html"
        )
