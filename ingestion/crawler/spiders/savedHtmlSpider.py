import asyncio
import hashlib
import re
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote, urljoin, urlsplit

import scrapy
from scrapy.http import HtmlResponse

from ingestion.bypassCollector.engines.stealthBrowserEngine import (
    StealthBrowserEngine,
)
from ingestion.crawler.spiders.genericSpider import GenericSpider
from ingestion.crawler.browserDetailFetcher import (
    BrowserDetailFetcher,
)
from ingestion.apiCollector.pagination import read_path
from parsing.pdfParser import PdfParser


_ITERATION_FINISHED = object()


def _get_next_result(iterator):
    """
    Read one result from the synchronous browser generator.

    A sentinel is returned when iteration finishes because
    StopIteration cannot safely enter an asyncio Future.
    """

    try:
        return next(iterator)

    except StopIteration:
        return _ITERATION_FINISHED


class SavedHtmlSpider(GenericSpider):
    """
    Parse a previously saved listing HTML.

    Detail pages can be fetched directly with Scrapy or
    through the configured browser engine.
    """

    name = "saved_html_spider"

    async def start(self):
        if self.config.get("document_download") and (
            self.config.get("detail_fetch_strategy") != "browser"
            or self.config.get("record_mode") not in {"list_detail", "list_optional_detail"}
        ):
            raise ValueError("Watchlist documents require browser details and a list/detail mode")

        if not self.task.source_file_path:
            raise ValueError(
                "source_file_path is required "
                "for saved_html strategy"
            )

        source_file = Path(
            self.task.source_file_path
        ).resolve()

        if not source_file.is_file():
            raise FileNotFoundError(
                f"Saved HTML was not found: {source_file}"
            )

        response = HtmlResponse(
            url=self.task.url,
            body=source_file.read_bytes(),
            encoding="utf-8",
        )

        detail_fetch_strategy = str(
            self.config.get(
                "detail_fetch_strategy",
                "direct",
            )
        ).strip().lower()

        if self.task.detail_items:
            iterator = self._iter_detail_items(
                detail_fetch_strategy
            )
        else:
            iterator = self.parse(response)

        if detail_fetch_strategy == "browser":
            loop = asyncio.get_running_loop()

            with ThreadPoolExecutor(
                max_workers=1,
                thread_name_prefix=(
                    "saved-html-browser"
                ),
            ) as executor:
                while True:
                    result = await loop.run_in_executor(
                        executor,
                        _get_next_result,
                        iterator,
                    )

                    if result is _ITERATION_FINISHED:
                        break

                    yield result

            return

        for result in iterator:
            yield result

    def _iter_detail_items(
        self,
        detail_fetch_strategy: str,
    ):
        """Fetch only the given detail items, e.g. those missing from an earlier crawl."""

        items = [
            {
                "list_data": dict(item.get("list_data") or {}),
                "record_id": item["record_id"],
                "detail_url": item["detail_url"],
            }
            for item in self.task.detail_items
        ]

        for item in items:
            self._expect_detail(
                item["record_id"],
                item["detail_url"],
                item["list_data"],
            )

        if detail_fetch_strategy == "browser":
            yield from self._fetch_browser_or_direct_pdfs(items)
            return

        if detail_fetch_strategy == "pdf":
            for item in items:
                yield scrapy.Request(
                    url=item["detail_url"],
                    callback=self.parse_optional_pdf_detail if self._is_optional_detail_mode() else self.parse_pdf_detail,
                    errback=(
                        self._handle_optional_detail_failure
                        if self._is_optional_detail_mode()
                        else self.detail_failed
                    ),
                    cb_kwargs=item,
                    dont_filter=True,
                )
            return

        for item in items:
            yield scrapy.Request(
                url=item["detail_url"],
                callback=self.parse_optional_detail if self._is_optional_detail_mode() else self.parse_detail,
                errback=self._handle_optional_detail_failure if self._is_optional_detail_mode() else self.detail_failed,
                cb_kwargs=item,
                dont_filter=True,
            )

    def _listing_entries(self, rows, response):
        """Optionally collect repeated rows before deduplicating detail requests."""
        grouping = self.config.get("discovery", {}).get("group_rows")
        panels = self.config.get("profile_panels")
        styles = "\n".join(response.xpath("//style/text()").getall()) if panels else ""
        groups = {}
        for row in rows:
            data = self._extract_fields(row, self.config.get("list_fields", {}))
            if panels:
                roles = data.get("roles") or []
                role = roles[0].get("position") if roles else None
                data["profile"] = self._extract_profile_panel(row, response, panels, styles, data.get("name"), role)
            url = self._extract_saved_detail_url(row=row, response=response)
            if not grouping:
                yield data, url
                continue
            key = tuple((data.get(k) or "").casefold() for k in grouping["keys"])
            if not all(key):
                continue
            if key not in groups:
                groups[key] = ({k: data[k] for k in grouping["keys"]}, url)
            entry, previous_url = groups[key]
            if url and not previous_url:
                groups[key] = (entry, url)
            for target, rule in grouping["collections"].items():
                values = entry.setdefault(target, [])
                item = {k: data.get(k) or "" for k in rule["fields"]}
                field = rule.get("split_field")
                if field:
                    for match in re.finditer(rule["pattern"], item[field]):
                        part = {**item, field: match.group().strip()}
                        if part not in values:
                            values.append(part)
                elif any(item.values()) and item not in values:
                    values.append(item)
        yield from groups.values()

    def _extract_profile_panel(self, row, response, config, styles, expected_name, expected_role):
        """Read a local profile panel linked to a card by its published classes."""
        cards = row.xpath(config["card_selector"])
        if len(cards) != 1:
            raise ValueError("Profile card was not found uniquely.")
        classes = set((cards[0].attrib.get("class") or "").split())
        matches = [panel for card, panel in config["class_pairs"].items() if card in classes]
        if len(matches) != 1:
            raise ValueError("Profile card has no unique panel mapping.")
        panel_class = matches[0]
        panels = response.xpath(
            "//*[contains(concat(' ', normalize-space(@class), ' '), $token)]",
            token=f" {panel_class} ",
        )
        if len(panels) != 1:
            raise ValueError(f"Profile panel {panel_class!r} was not found uniquely.")
        panel = panels[0]
        if config.get("name_selector"):
            name_and_role = "".join(panel.xpath(config["name_selector"]).getall())
            canonical = lambda name: re.sub(r"[\W_]+", "", (name or "").casefold())
            if (not expected_name or not expected_role
                    or canonical(name_and_role) != canonical(expected_name) + canonical(expected_role)):
                raise ValueError(f"Profile panel {panel_class!r} does not match the card name.")
        parts = [self._clean_text(value) for value in panel.xpath(config["text_selector"]).getall()]
        biography = "\n".join(part for part in parts if part)
        if not biography:
            raise ValueError(f"Profile panel {panel_class!r} has no text.")

        image_class = config.get("image_class", "infoboxpic")
        images = panel.xpath(
            ".//*[contains(concat(' ', normalize-space(@class), ' '), $token)]",
            token=f" {image_class} ",
        )
        inline = images[0].attrib.get("style", "") if images else ""
        rules = re.finditer(
            r"(?:^|})\s*\." + re.escape(panel_class) + r"\s+\."
            + re.escape(image_class) + r"\s*\{([^}]*)\}", styles, re.DOTALL,
        )
        image_url = None
        for style in (inline, *(rule.group(1) for rule in reversed(list(rules)))):
            match = re.search(r"background-image\s*:[^;]*?url\(\s*(['\"]?)(.*?)\1\s*\)", style, re.I)
            if match:
                candidate = urljoin(response.url, match.group(2).strip())
                parsed = urlsplit(candidate)
                if parsed.scheme in {"http", "https"} and parsed.path and not parsed.path.endswith("/"):
                    image_url = quote(candidate, safe=":/?#[]@!$&'()*+,;=%")
                    break
        return {"biography": biography, "image_url": image_url}

    def parse(self, response):
        try:
            yield from self._parse_saved_listing(response)
            if self._requires_detail() or self._is_optional_detail_mode():
                self.pagination_state["complete"] = True
        except Exception as error:
            if self._requires_detail() or self._is_optional_detail_mode():
                self.pagination_state["error"] = (
                    f"{response.url}: {type(error).__name__}: {error}"
                )
            raise

    def _parse_saved_listing(self, response):
        self.current_url = response.url

        discovery = self.config.get(
            "discovery",
            {},
        )

        row_selector = discovery.get(
            "row_selector"
        )

        if not row_selector:
            raise ValueError(
                "row_selector is required"
            )

        record_mode = str(
            self.config.get(
                "record_mode",
                "listing_only",
            )
        ).strip().lower()

        if record_mode not in {
            "listing_only",
            "list_detail",
            "list_optional_detail",
        }:
            raise ValueError(
                f"Unsupported record_mode: {record_mode}"
            )

        rows = self._select_nodes(
            response,
            selector=row_selector,
            selector_type=discovery.get(
                "selector_type",
                "css",
            ),
        )

        if record_mode == "list_detail" and not rows:
            raise ValueError(f"No listing rows found at {response.url}")

        self.logger.info(
            "Listing rows discovered before "
            "deduplication: %s",
            len(rows),
        )

        pending_details = []
        seen_record_ids = set()

        for list_data, detail_url in self._listing_entries(rows, response):
            if record_mode == "listing_only":
                record_id = (
                    self._extract_record_id(detail_url, list_data)
                    if detail_url
                    else None
                )

                if record_id is not None:
                    if record_id in seen_record_ids:
                        self.logger.debug(
                            "Skipping duplicate record: %s",
                            record_id,
                        )
                        continue

                    seen_record_ids.add(record_id)

                record = {
                    "source_record_id": record_id,
                    "list": list_data,
                }

                if detail_url:
                    record["detail_url"] = detail_url
                    if any(a.get("role") == "detail_page" for a in self.config.get("attachments", [])):
                        record = self._build_optional_detail_record(
                            list_data=list_data, record_id=record_id, detail_url=detail_url
                        )

                self.records.append(record)
                yield record
                continue

            record_id_config = self.config.get("record_id", {})
            required_listing_id = (
                record_mode == "list_optional_detail"
                and record_id_config.get("required", False)
            )
            record_id = None
            if required_listing_id and record_id_config.get("strategy") != "field":
                raise ValueError("A required optional-detail ID must come from a listing field")
            if record_mode == "list_optional_detail" and record_id_config.get("strategy") == "field":
                record_id = self._extract_record_id(None, list_data)
                if required_listing_id and not record_id:
                    raise ValueError(f"Missing required listing record ID at {response.url}")

            if detail_url and not record_id:
                record_id = self._extract_record_id(detail_url, list_data)

            if record_mode == "list_optional_detail" and record_id:
                if record_id in seen_record_ids:
                    self.logger.debug("Skipping duplicate record: %s", record_id)
                    continue
                seen_record_ids.add(record_id)

            if not detail_url:
                if record_mode == "list_optional_detail":
                    record = self._build_optional_detail_record(
                        list_data=list_data,
                        record_id=record_id,
                    )
                    self.records.append(record)
                    yield record
                elif record_mode == "list_detail":
                    raise ValueError(f"Listing row has no detail link at {response.url}: {list_data}")
                continue

            if not record_id:
                if record_mode == "list_detail":
                    raise ValueError(f"Missing listing record ID at {response.url}")
                if record_mode == "list_optional_detail":
                    record = self._build_optional_detail_record(list_data=list_data, detail_url=detail_url)
                    self.records.append(record)
                    yield record
                continue

            if record_mode != "list_optional_detail" and record_id in seen_record_ids:
                self.logger.debug(
                    "Skipping duplicate record: %s",
                    record_id,
                )
                continue

            if record_mode != "list_optional_detail":
                seen_record_ids.add(record_id)

            pending_details.append(
                {
                    "list_data": list_data,
                    "record_id": record_id,
                    "detail_url": detail_url,
                }
            )

        if record_mode not in {
            "list_detail",
            "list_optional_detail",
        }:
            return

        self.logger.info(
            "Unique detail pages queued: %s",
            len(pending_details),
        )

        if not pending_details and record_mode == "list_optional_detail":
            return

        if not pending_details:
            raise ValueError(
                "No detail pages were discovered "
                "from saved listing HTML."
            )

        for item in pending_details:
            self._expect_detail(
                item["record_id"],
                item["detail_url"],
                item["list_data"],
            )

        detail_fetch_strategy = str(
            self.config.get(
                "detail_fetch_strategy",
                "direct",
            )
        ).strip().lower()

        if detail_fetch_strategy == "direct":
            for item in pending_details:
                yield scrapy.Request(
                    url=item["detail_url"],
                    callback=self.parse_optional_detail if record_mode == "list_optional_detail" else self.parse_detail,
                    errback=(
                        self._handle_optional_detail_failure
                        if record_mode == "list_optional_detail"
                        else self.detail_failed
                    ),
                    cb_kwargs=item,
                    dont_filter=True,
                )

            return

        if detail_fetch_strategy == "browser":
            yield from self._fetch_browser_or_direct_pdfs(pending_details)
            return

        if detail_fetch_strategy == "pdf":
            for item in pending_details:
                yield scrapy.Request(
                    url=item["detail_url"],
                    callback=self.parse_optional_pdf_detail if record_mode == "list_optional_detail" else self.parse_pdf_detail,
                    errback=(
                        self._handle_optional_detail_failure
                        if record_mode == "list_optional_detail"
                        else self.detail_failed
                    ),
                    cb_kwargs=item,
                    dont_filter=True,
                )
            return

        raise ValueError(
            "Unsupported detail_fetch_strategy: "
            f"{detail_fetch_strategy}"
        )

    def _fetch_browser_or_direct_pdfs(self, items):
        if not self.config.get("direct_pdf_details"):
            yield from self._fetch_browser_details(items)
            return

        pdf_items = [item for item in items
                     if urlsplit(item["detail_url"]).path.lower().endswith(".pdf")]
        browser_items = [item for item in items if item not in pdf_items]
        document_config = self.config.get("document_download", {})
        optional = self._is_optional_detail_mode() and not document_config.get("required", False)

        for item in pdf_items:
            yield scrapy.Request(
                url=item["detail_url"],
                callback=self.parse_optional_pdf_detail if optional else self.parse_pdf_detail,
                errback=self._handle_optional_detail_failure if optional else self.detail_failed,
                cb_kwargs=item,
                meta={"download_maxsize": document_config.get("max_size_bytes", 100_000_000)},
                dont_filter=True,
            )

        if browser_items:
            yield from self._fetch_browser_details(browser_items)

    def _fetch_browser_details(
        self,
        pending_details,
    ):
        """
        Fetch Watchlist detail pages through the
        shared browser fetcher.

        Successful responses use the shared crawler record shape. Optional
        detail mode falls back to the listing record when a fetch fails.
        """

        if self.storage is None:
            raise ValueError(
                "Crawler storage is required "
                "for browser detail pages."
            )

        browser_config = self.config.get(
            "detail_browser",
            {},
        )

        storage_config = self.config.get(
            "storage",
            {},
        )

        fetcher = BrowserDetailFetcher(
            browser_config=browser_config,
            storage_config=storage_config,

            # Preserve the existing Watchlist
            # attachments/members/{record_id}.html
            # cache location.
            cache_path_builder=(
                lambda item: (
                    self.storage.detail_path
                    / f"{item['record_id']}.html"
                )
            ),

            # Keep this injected so the existing
            # Watchlist regression tests continue
            # patching the same engine.
            engine_factory=(
                StealthBrowserEngine
            ),

            component_logger=self.logger,
        )

        for (
            item,
            detail_response,
        ) in fetcher.fetch(
            pending_details,
            **({"require_live_page": True} if self.config.get("document_download") else {}),
        ):
            if detail_response is None:
                if (self._is_optional_detail_mode()
                        and not self.config.get("document_download", {}).get("required", False)):
                    record = self._build_optional_detail_record(
                        list_data=item.get("list_data", {}),
                        record_id=item.get("record_id"),
                        detail_url=item.get("detail_url"),
                        fetch_error=item.get("fetch_error"),
                        fetch_error_type=item.get("fetch_error_type"),
                        fetch_error_category=item.get("fetch_error_category"),
                    )
                    self.records.append(record)
                    yield record
                    continue

                expected = self._expected_by_id.get(
                    str(item.get("record_id"))
                )

                if expected is not None:
                    expected["error"] = item.get("fetch_error")
                    expected["error_type"] = item.get("fetch_error_type")
                    expected["error_category"] = item.get("fetch_error_category")
                    expected["permanent"] = False

                self.logger.error(
                    "Watchlist detail was not successfully read; "
                    "record remains pending. "
                    "record_id=%s url=%s error_category=%s error=%s",
                    item.get("record_id"),
                    item.get("detail_url"),
                    item.get("fetch_error_category"),
                    item.get("fetch_error"),
                )
                continue

            # GenericSpider.parse_detail builds the shared Watchlist record:
            #
            # source_record_id
            # list
            # detail
            # attachments
            # detail_url
            # detail_file_path (when the page is saved)
            try:
                yield from super().parse_detail(
                    response=detail_response,
                    list_data=item["list_data"],
                    record_id=item["record_id"],
                    detail_url=item["detail_url"],
                    prepare_record=lambda record: self._enrich_detail_documents(record, fetcher),
                )
            except Exception as error:
                if self._is_optional_detail_mode() and not self.config.get("document_download", {}).get("required", False):
                    record = self._build_optional_detail_record(
                        item["list_data"], item["record_id"], item["detail_url"],
                        fetch_error=str(error), fetch_error_type=type(error).__name__,
                        fetch_error_category="DETAIL_PARSE_FAILED",
                    )
                    self.logger.warning("Optional detail could not be parsed. url=%s error=%s", item["detail_url"], error)
                    self.records.append(record)
                    yield record
                    continue
                if not self.config.get("document_download"):
                    raise
                expected = self._expected_by_id.get(str(item["record_id"]))
                if expected is not None:
                    expected.update(error=str(error), error_type=type(error).__name__,
                                    error_category="DOCUMENT_FAILED", permanent=False)
                self.logger.exception(
                    "Required detail document remains pending. record_id=%s url=%s",
                    item["record_id"], item["detail_url"],
                )

    def _enrich_detail_documents(self, record, fetcher):
        """Keep downloaded documents and all parsed text on one watchlist person.

        Runs in the browser iterator's thread before record completion, so PDF
        failures use the existing missing-detail retry path. Config supplies
        only field paths and parser/transport settings, never executable code.
        """
        settings = self.config.get("document_download")
        if not settings:
            return
        if settings.get("transport") != "browser":
            raise ValueError("Watchlist detail documents require browser transport")
        parser_settings = settings.get("parser") or {}
        if (settings.get("type") != "pdf" or parser_settings.get("type") != "pdf"
                or parser_settings.get("mode") != "text"):
            raise ValueError("Watchlist detail documents require a PDF parser in text mode")
        attempts = settings.get("retry", 3)
        if type(attempts) is not int or attempts < 1:
            raise ValueError("document_download.retry must be a positive integer")
        urls = []
        for field in settings.get("url_fields", []):
            values = read_path(record, field)
            for value in values if isinstance(values, list) else [values]:
                if value:
                    url = urljoin(record["detail_url"], value)
                    if url not in urls:
                        urls.append(url)
        record.update(DocumentUrls=urls, DocumentFilePaths=[], DocumentFileUrls=[],
                      DocumentFiles=[], DocumentTexts=[], DocumentBodyText="", DocumentErrors=[])
        if not urls and settings.get("required", False):
            raise ValueError("Required document URL was not found on the detail page")
        for url in urls:
            try:
                if urlsplit(url).scheme not in {"http", "https"}:
                    raise ValueError("Document URL must use HTTP or HTTPS")
                for attempt in range(attempts):
                    try:
                        payload, metadata = fetcher.download_document(
                            url, page_url=record["detail_url"],
                            timeout_seconds=settings.get("timeout_seconds", 900),
                            max_bytes=settings.get("max_size_bytes", 100_000_000),
                        )
                        if not payload.startswith(b"%PDF-"):
                            raise ValueError("Downloaded document is not a PDF")
                        break
                    except Exception:
                        if attempt == attempts - 1:
                            raise
                        self.logger.warning("Retrying attachment %s (%s/%s)",
                                            url, attempt + 2, attempts)
                file_hash = hashlib.sha256(payload).hexdigest()
            except Exception as error:
                record["DocumentErrors"].append({"url": url, "stage": "download", "error": str(error)})
                continue

            stage = "download"

            def document_saved(local_path):
                nonlocal stage
                record["DocumentFilePaths"].append(local_path)
                record["DocumentFileUrls"].append(url)
                record["DocumentFiles"].append({
                    **metadata, "final_url": metadata.get("final_url") or url,
                    "file_type": "pdf", "url": url, "local_path": local_path,
                    "file_hash": file_hash,
                })
                stage = "parse"

            try:
                _, parsed = self._save_and_parse_pdf(
                    payload, parser_settings, storage_id=file_hash, on_saved=document_saved)
                if len(parsed) != 1:
                    raise ValueError("PDF text mode must yield exactly one record")
                text = parsed[0].get("BodyText") or ""
                for pattern in settings.get("reject_text_patterns", []):
                    if re.search(pattern, text, flags=re.IGNORECASE | re.DOTALL):
                        raise ValueError("Document text matches a configured unavailable-content pattern")
                record["DocumentTexts"].append({"url": url, **parsed[0]})
            except Exception as error:
                record["DocumentErrors"].append({"url": url, "stage": stage, "error": str(error)})
        record["DocumentBodyText"] = "\n\n".join(
            f"Document: {document['url']}\n{document.get('BodyText') or ''}"
            for document in record["DocumentTexts"]
        )
        if settings.get("required", False) and record["DocumentErrors"]:
            raise ValueError(f"Required document work failed: {record['DocumentErrors']}")

    def _save_and_parse_pdf(self, content, parser_config, *, storage_id=None, on_saved=None):
        """Save or temporarily hold PDF bytes and parse them with the shared parser."""
        saved_path = None
        temporary_path = None
        try:
            if storage_id is not None:
                saved_path = self.storage.save_detail_file(
                    record_id=storage_id, content=content, extension="pdf")
                parse_path = Path(saved_path)
                if on_saved is not None:
                    on_saved(saved_path)
            else:
                with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as temporary:
                    temporary.write(content)
                    temporary_path = Path(temporary.name)
                parse_path = temporary_path
            parsed = list(PdfParser().parse(
                file_path=parse_path, config={"parser": parser_config}))
            return saved_path, parsed
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)

    def parse_optional_pdf_detail(self, response, list_data, record_id, detail_url):
        try:
            yield from self.parse_pdf_detail(response, list_data, record_id, detail_url)
        except Exception as error:
            self.logger.warning("Optional PDF detail could not be parsed. url=%s error=%s", detail_url, error)
            record = self._build_optional_detail_record(
                list_data, record_id, detail_url,
                fetch_error=str(error), fetch_error_type=type(error).__name__,
                fetch_error_category="DETAIL_PARSE_FAILED",
            )
            self.records.append(record)
            yield record

    def parse_pdf_detail(self, response, list_data, record_id, detail_url):
        """Parse a PDF linked from a saved HTML listing.

        The normal SavedHtmlSpider path expects HTML detail pages.  Some
        official directories link directly to text PDFs instead.  This path
        persists the PDF when configured, extracts native text through the
        shared PdfParser, and returns the same raw record shape as HTML detail
        pages so mapping and attachment processing remain unchanged.
        """
        pdf_config = self.config.get("pdf_detail", {}) or {}
        parser_config = dict(pdf_config.get("parser") or {})
        parser_config.setdefault("mode", "text")
        document_settings = (
            self.config.get("document_download", {})
            if self.config.get("direct_pdf_details") else {}
        )
        if document_settings:
            if not response.body.startswith(b"%PDF-"):
                raise ValueError("Downloaded document is not a PDF")
            if len(response.body) > document_settings.get("max_size_bytes", 100_000_000):
                raise ValueError("Downloaded document exceeds the configured size limit")
            parser_config.update(document_settings.get("parser") or {})

        storage_id = (
            self._pdf_storage_id(record_id, detail_url)
            if self.config.get("storage", {}).get("save_detail_pages", False)
            else None
        )
        saved_path, parsed = self._save_and_parse_pdf(
            response.body, parser_config, storage_id=storage_id)
        profile_text = "\n\n".join(
            str(item.get("BodyText") or "").strip()
            for item in parsed
            if item.get("BodyText")
        ).strip()

        if not profile_text:
            raise ValueError("PDF detail did not contain extractable text")

        if document_settings:
            for pattern in document_settings.get("reject_text_patterns", []):
                if re.search(pattern, profile_text, flags=re.IGNORECASE | re.DOTALL):
                    raise ValueError("Document text matches a configured unavailable-content pattern")
            if not saved_path:
                raise ValueError("Direct PDF documents require saved detail files")

        detail = {"profile_text": profile_text}
        for field_name, field_config in (
            pdf_config.get("fields", {}) or {}
        ).items():
            value = self._extract_pdf_field(
                profile_text,
                field_config,
            )
            if value not in (None, "", []):
                detail[field_name] = value

        record = {
            "source_record_id": record_id,
            "list": list_data,
            "detail": detail,
            "attachments": [{
                "type": self._detail_attachment_type("Document"),
                "url": detail_url,
            }],
            "detail_url": detail_url,
        }

        if saved_path:
            record["detail_file_path"] = saved_path

        if document_settings:
            record["detail"]["resume_url"] = detail_url
            record["attachments"] = [{"type": "DOCUMENT", "url": detail_url}]
            record.update(
                DocumentUrls=[detail_url], DocumentFilePaths=[saved_path],
                DocumentFileUrls=[detail_url],
                DocumentFiles=[{"url": detail_url, "final_url": response.url,
                                "local_path": saved_path, "file_type": "pdf",
                                "file_hash": hashlib.sha256(response.body).hexdigest()}],
                DocumentTexts=[{"url": detail_url, "BodyText": profile_text}],
                DocumentBodyText=f"Document: {detail_url}\n{profile_text}",
                DocumentErrors=[],
            )

        self.records.append(record)
        yield record

    @staticmethod
    def _pdf_storage_id(record_id, detail_url):
        raw = f"{record_id}|{detail_url}"
        readable = re.sub(r"[^A-Za-z0-9]", "", str(record_id))
        readable = readable[:64] or "detail"
        digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]
        return f"{readable}{digest}"

    @staticmethod
    def _extract_pdf_field(text, field_config):
        pattern = field_config.get("pattern")
        if not pattern:
            return None

        flags = 0
        if field_config.get("ignore_case"):
            flags |= re.IGNORECASE
        if field_config.get("multiline"):
            flags |= re.MULTILINE
        if field_config.get("dotall"):
            flags |= re.DOTALL

        section_start_pattern = field_config.get("section_start_pattern")
        if section_start_pattern:
            section_start = re.search(
                section_start_pattern,
                text,
                flags,
            )
            if not section_start:
                return [] if field_config.get("multiple") else None

            section_text = text[section_start.end():]
            section_end_pattern = field_config.get("section_end_pattern")
            if section_end_pattern:
                section_end = re.search(
                    section_end_pattern,
                    section_text,
                    flags,
                )
                if section_end:
                    section_text = section_text[:section_end.start()]

            text = section_text

        matcher = re.compile(pattern, flags)
        group = field_config.get("group", "value")
        matches = list(matcher.finditer(text))

        values = []
        for match in matches:
            try:
                value = match.group(group)
            except (IndexError, KeyError):
                value = match.group(0)
            if value:
                values.append(" ".join(value.split()).strip())

        if field_config.get("multiple"):
            return values
        return values[0] if values else None

    def _detail_attachment_type(self, default):
        for config in self.config.get("attachments", []):
            if (
                config.get("role") == "detail_page"
                or config.get("type") == "DETAIL_PAGE"
            ):
                return config.get("type", default)
        return default

    def _extract_saved_detail_url(
        self,
        row,
        response,
    ):
        discovery = self.config.get(
            "discovery",
            {},
        )

        selector = discovery.get(
            "detail_link_selector"
        )

        if not selector:
            return None

        selected = self._select_nodes(
            row,
            selector=selector,
            selector_type=discovery.get(
                "detail_link_selector_type",
                "css",
            ),
        )

        attribute = discovery.get(
            "detail_link_attribute",
            "href",
        )

        href = (
            selected.attrib.get(attribute)
            if selected
            else None
        )

        if not href:
            return None

        href = href.strip()
        if not href or href == "#":
            return None

        # Preserve valid absolute URLs, including encoded characters and URLs
        # appearing inside their query strings. Some malformed links instead
        # contain another absolute URL inside an invalid outer address.
        try:
            parts = urlsplit(href)
            if (parts.scheme in {"http", "https"} and parts.hostname
                    and not re.search(r"\s", href)):
                return href
        except ValueError:
            pass

        # Lookahead finds overlapping schemes, including after an encoded
        # space in an invalid prefix, without decoding a valid path or query.
        for candidate in reversed(
            re.findall(r"(?=(https?://[^\s\"']+))", href)
        ):
            try:
                parts = urlsplit(candidate)
            except ValueError:
                continue

            if parts.scheme in {"http", "https"} and parts.hostname:
                return candidate

        return response.urljoin(href)

    @staticmethod
    def _select_nodes(
        node,
        selector,
        selector_type="css",
    ):
        selector_type = str(
            selector_type
        ).strip().lower()

        if selector_type == "xpath":
            return node.xpath(selector)

        if selector_type == "css":
            return node.css(selector)

        raise ValueError(
            f"Unsupported selector_type: {selector_type}"
        )
