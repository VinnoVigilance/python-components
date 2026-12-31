import re
import hashlib
from html import escape
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit, urljoin, urldefrag

import scrapy

from ingestion.crawler.pagination import (
    PaginationError, resolve_next_page_url, resolve_numbered_page_url,
)


class GenericSpider(scrapy.Spider):
    name = "generic_source_spider"
    PERMANENT_HTTP_STATUSES = {404, 410}

    def __init__(self, task, crawler_config, storage, records, expected_details=None, pagination_state=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.task = task
        self.config = crawler_config
        self.storage = storage
        self.records = records
        self.expected_details = [] if expected_details is None else expected_details
        self._expected_by_id = {}
        self._seen_optional_record_ids = set()
        self.pagination_state = (
            pagination_state if pagination_state is not None
            else {"complete": False, "error": None}
        )
        self._visited_listing_urls = set()
        self._listing_pages = []

    async def start(self):
        if self.task.detail_items:
            for request in self._detail_item_requests():
                yield request
            return

        request_options = {
            "url": self._build_start_url(),
            "callback": self.parse,
            "dont_filter": True,
        }
        if self._uses_next_link_pagination() or self._requires_detail() or self._is_optional_detail_mode():
            request_options["errback"] = self.listing_failed
        yield scrapy.Request(**request_options)

    def _expect_detail(self, record_id, detail_url, list_data):
        item = {"record_id": record_id, "detail_url": detail_url, "list_data": dict(list_data)}
        self.expected_details.append(item)
        self._expected_by_id[str(record_id)] = item

    def _detail_item_requests(self):
        """Request only the given detail pages, e.g. those missing from an earlier crawl."""
        for item in self.task.detail_items:
            cb_kwargs = {
                "list_data": dict(item.get("list_data") or {}),
                "record_id": item["record_id"],
                "detail_url": item["detail_url"],
            }
            self._expect_detail(cb_kwargs["record_id"], cb_kwargs["detail_url"], cb_kwargs["list_data"])
            yield scrapy.Request(
                url=item["detail_url"],
                callback=self.parse_optional_detail if self._is_optional_detail_mode() else self.parse_detail,
                errback=self._handle_optional_detail_failure if self._is_optional_detail_mode() else self.detail_failed,
                cb_kwargs=cb_kwargs,
                dont_filter=True,
            )

    def detail_failed(self, failure):
        """Note why a detail page failed; 404/410 and redirect loops are broken on the source."""
        request = failure.request
        status = getattr(getattr(failure.value, "response", None), "status", None)
        message = failure.getErrorMessage()
        error_category = (
            "HTTP_NOT_FOUND" if status == 404 else
            "HTTP_GONE" if status == 410 else
            "HTTP_ERROR" if status else
            "REDIRECT_LIMIT" if "max redirections" in message.lower() else
            "REQUEST_FAILED"
        )
        item = self._expected_by_id.get(str(request.cb_kwargs.get("record_id")))

        if item is not None:
            item["error"] = f"HTTP {status}" if status else message
            item["error_type"] = type(failure.value).__name__
            item["error_category"] = error_category
            item["http_status"] = status
            item["permanent"] = (
                status in self.PERMANENT_HTTP_STATUSES
                or "max redirections" in message.lower()
            )

        self.logger.error(
            "Detail request failed. url=%s error_category=%s http_status=%s error=%s",
            request.url, error_category, status, message,
        )

    def _uses_next_link_pagination(self):
        return str(
            self.config.get("pagination", {}).get("type", "none")
        ).strip().lower() == "next_link"

    def _requires_detail(self):
        return str(self.config.get("record_mode", "")).strip().lower() == "list_detail"

    def _is_optional_detail_mode(self):
        return str(self.config.get("record_mode", "")).strip().lower() == "list_optional_detail"

    def _handle_optional_detail_failure(self, failure):
        """Return the listing record when a direct detail request fails."""

        item = dict(
            getattr(failure.request, "cb_kwargs", {})
        )
        status = getattr(getattr(failure.value, "response", None), "status", None)
        error_category = (
            "HTTP_NOT_FOUND" if status == 404 else
            "HTTP_GONE" if status == 410 else
            "HTTP_ERROR" if status else
            "REQUEST_FAILED"
        )
        record = self._build_optional_detail_record(
            list_data=item.get("list_data", {}),
            record_id=item.get("record_id"),
            detail_url=item.get("detail_url"),
            fetch_error=str(failure.value),
            fetch_error_type=type(failure.value).__name__,
            fetch_error_category=error_category,
            fetch_http_status=status,
        )
        self.logger.warning(
            "Optional detail was not successfully read; keeping listing data. "
            "url=%s error_category=%s http_status=%s error=%s",
            item.get("detail_url"), error_category, status, record.get("fetch_error"),
        )
        self.records.append(record)
        yield record

    def parse_optional_detail(self, response, list_data, record_id, detail_url):
        try:
            yield from self.parse_detail(response, list_data, record_id, detail_url)
        except Exception as error:
            self.logger.warning("Optional detail could not be parsed. url=%s error=%s", detail_url, error)
            record = self._build_optional_detail_record(
                list_data, record_id, detail_url,
                fetch_error=str(error), fetch_error_type=type(error).__name__,
                fetch_error_category="DETAIL_PARSE_FAILED",
            )
            self.records.append(record)
            yield record

    def _build_optional_detail_record(
        self,
        list_data,
        record_id=None,
        detail_url=None,
        fetch_error=None,
        fetch_error_type=None,
        fetch_error_category=None,
        fetch_http_status=None,
    ):
        attachments = []

        if detail_url:
            detail_type = "DETAIL_PAGE"

            for config in self.config.get("attachments", []):
                if (
                    config.get("role") == "detail_page"
                    or config.get("type") == "DETAIL_PAGE"
                ):
                    detail_type = config.get("type", "DETAIL_PAGE")
                    break

            if (
                detail_type == "DETAIL_PAGE"
                and str(self.config.get("detail_fetch_strategy", "")).lower()
                == "pdf"
            ):
                detail_type = "Document"

            attachments.append(
                {
                    "type": detail_type,
                    "url": detail_url,
                }
            )

        record = {
            "source_record_id": record_id,
            "list": list_data,
            "detail": {},
            "attachments": attachments,
        }

        if detail_url:
            record["detail_url"] = detail_url

        if fetch_error:
            record["fetch_error"] = fetch_error

        if fetch_error_type:
            record["fetch_error_type"] = fetch_error_type

        if fetch_error_category:
            record["fetch_error_category"] = fetch_error_category

        if fetch_http_status is not None:
            record["fetch_http_status"] = fetch_http_status

        return record

    def listing_failed(self, failure):
        self.pagination_state["complete"] = False
        self.pagination_state["error"] = (
            f"{failure.request.url}: {failure.getErrorMessage()}"
        )
        self.logger.error(
            "Listing page failed: %s", self.pagination_state["error"]
        )

    def parse(self, response):
        if not self._uses_next_link_pagination():
            try:
                yield from self._parse_listing_records(response)
                if self._requires_detail() or self._is_optional_detail_mode():
                    self.pagination_state["complete"] = True
            except Exception as error:
                if self._requires_detail() or self._is_optional_detail_mode():
                    self.pagination_state["error"] = (
                        f"{response.url}: {type(error).__name__}: {error}"
                    )
                raise
            return

        try:
            current_url = urldefrag(response.url)[0]
            if current_url in self._visited_listing_urls:
                raise PaginationError("A listing page was visited twice")
            self._visited_listing_urls.add(current_url)

            if self.config.get("storage", {}).get("save_listing_page", False):
                body = "".join(response.xpath("//body/node()").getall())
                if not response.xpath("//body"):
                    raise PaginationError("Listing page has no HTML body")
                self._listing_pages.append((response.url, body))

            yield from self._parse_listing_records(response)
            next_url = self._next_listing_url(response)

            if next_url:
                self.logger.info(
                    "Listing page %s parsed; next: %s",
                    len(self._visited_listing_urls), next_url,
                )
                yield scrapy.Request(
                    url=next_url,
                    callback=self.parse,
                    errback=self.listing_failed,
                )
                return

            if self._listing_pages:
                sections = [
                    '<section data-listing-url="' + escape(url, quote=True)
                    + '">' + body + '</section>'
                    for url, body in self._listing_pages
                ]
                self.storage.save_source_html(
                    "<!DOCTYPE html><html><body>"
                    + "".join(sections) + "</body></html>"
                )

            self.pagination_state["complete"] = True
            self.logger.info(
                "Listing pagination completed: %s pages",
                len(self._visited_listing_urls),
            )
        except Exception as error:
            self.pagination_state["complete"] = False
            self.pagination_state["error"] = (
                f"{response.url}: {type(error).__name__}: {error}"
            )
            raise

    def _next_listing_url(self, response):
        pagination = self.config.get("pagination", {})
        required_selector = pagination.get("required_page_selector")
        if required_selector and not response.css(required_selector):
            raise PaginationError("Required listing-page marker was not found")
        selector = pagination.get("next_link_selector")
        if not selector:
            raise PaginationError("pagination.next_link_selector is required")

        selector_type = pagination.get("next_link_selector_type", "css")
        if selector_type == "css":
            nodes = response.css(selector)
        elif selector_type == "xpath":
            nodes = response.xpath(selector)
        else:
            raise PaginationError("Unsupported next-link selector type")

        if not nodes:
            return None

        attribute = pagination.get("next_link_attribute", "href")
        if not isinstance(attribute, str) or not attribute.strip():
            raise PaginationError("next_link_attribute must be a non-empty string")
        query_param = pagination.get("next_link_query_param")
        urls = set()
        for node in nodes:
            href = node.attrib.get(attribute)
            if href is None:
                raise PaginationError(f"Next-page element has no {attribute}")
            if query_param is not None:
                urls.add(resolve_numbered_page_url(
                    response.url, href, query_param,
                    visited_urls=self._visited_listing_urls,
                ))
            else:
                urls.add(resolve_next_page_url(
                    response.url, href,
                    visited_urls=self._visited_listing_urls,
                ))

        if len(urls) != 1:
            raise PaginationError("Multiple different next-page links found")

        max_pages = int(pagination.get("max_pages", 100))
        if max_pages < 1 or len(self._visited_listing_urls) >= max_pages:
            raise PaginationError("Pagination max_pages reached before the end")

        return urls.pop()

    def _parse_listing_records(self, response):
        self.current_url = response.url
        storage_config = self.config.get("storage", {})

        if (
            storage_config.get("save_listing_page", False)
            and not self._uses_next_link_pagination()
        ):
            self.storage.save_source_html(response.text)

        row_selector = self.config.get("discovery", {}).get("row_selector")

        if not row_selector:
            raise ValueError("row_selector is required")

        page_fields = self.config.get("page_fields", {})
        page_data = self._extract_fields(response, page_fields) if page_fields else {}

        rows = response.css(row_selector)
        if self._requires_detail() and not rows:
            raise ValueError(f"No listing rows found at {response.url}")

        for row in rows:
            list_data = self._extract_fields(row, self.config.get("list_fields", {}))

            if page_data:
                list_data = {**page_data, **list_data}

            optional = self._is_optional_detail_mode()
            record_id_config = self.config.get("record_id", {})
            required_listing_id = optional and record_id_config.get("required", False)
            record_id = None
            if required_listing_id and record_id_config.get("strategy") != "field":
                raise ValueError("A required optional-detail ID must come from a listing field")
            if optional and record_id_config.get("strategy") == "field":
                record_id = self._extract_record_id(None, list_data)
                if required_listing_id and not record_id:
                    raise ValueError(f"Missing required listing record ID at {response.url}")

            detail_url = self._extract_detail_url(row, response)

            if detail_url and not record_id:
                record_id = self._extract_record_id(detail_url, list_data)

            if optional and record_id:
                identity = str(record_id)
                if identity in self._seen_optional_record_ids:
                    continue
                self._seen_optional_record_ids.add(identity)

            if not detail_url:
                if self._requires_detail():
                    raise ValueError(f"Listing row has no detail link at {response.url}: {list_data}")
                if optional:
                    record = self._build_optional_detail_record(list_data, record_id)
                    self.records.append(record)
                    yield record
                continue

            if not record_id:
                if self._requires_detail():
                    raise ValueError(f"Missing listing record ID at {response.url}")
                if optional:
                    record = self._build_optional_detail_record(list_data, detail_url=detail_url)
                    self.records.append(record)
                    yield record
                continue

            if str(record_id) in self._expected_by_id:
                continue

            self._expect_detail(record_id, detail_url, list_data)

            yield scrapy.Request(
                url=detail_url,
                callback=self.parse_optional_detail if optional else self.parse_detail,
                errback=self._handle_optional_detail_failure if optional else self.detail_failed,
                cb_kwargs={
                    "list_data": list_data,
                    "record_id": record_id,
                    "detail_url": detail_url,
                },
                dont_filter=True,
            )

    def parse_detail(self, response, list_data, record_id, detail_url, *, prepare_record=None):
        self.current_url = response.url
        detail_data = self._extract_fields(response, self.config.get("detail_fields", {}))
        if self._requires_detail():
            missing = [
                name for name, options in self.config.get("detail_fields", {}).items()
                if options.get("required") and not detail_data.get(name)
            ]
            if missing:
                item = self._expected_by_id.get(str(record_id))
                if item is not None:
                    item["error"] = "Required detail fields missing: " + ", ".join(missing)
                    item["error_category"] = "REQUIRED_DETAIL_MISSING"
                self.logger.error("Required detail fields missing. url=%s fields=%s", detail_url, missing)
                return
        detail_file_path = None

        if self.config.get("storage", {}).get("save_detail_pages", False):
            detail_file_path = self.storage.save_detail_html(
                record_id=record_id,
                content=response.text,
            )

        attachments = self._extract_attachments(
            response=response,
            detail_url=detail_url,
        )

        for field_name, field_config in self.config.get("list_fields", {}).items():
            attach_type = field_config.get("as_attachment")
            if attach_type:
                value = list_data.pop(field_name, None)
                if value:
                    attachments.append({"type": attach_type, "url": response.urljoin(value)})

        record = {
            "source_record_id": record_id,
            "list": list_data,
            "detail": detail_data,
            "attachments": attachments,
            "detail_url": detail_url,
        }

        if detail_file_path:
            record["detail_file_path"] = detail_file_path

        # Required document work must finish before this record counts as acquired.
        if prepare_record is not None:
            prepare_record(record)

        self.records.append(record)
        yield record

    def _build_start_url(self):
        pagination = self.config.get("pagination", {})

        if pagination.get("type", "none") != "query_params":
            return self.task.url

        params = pagination.get("params", {})

        if not params:
            return self.task.url

        url_parts = urlsplit(self.task.url)
        query = dict(parse_qsl(url_parts.query))
        query.update(params)

        return urlunsplit(
            (
                url_parts.scheme,
                url_parts.netloc,
                url_parts.path,
                urlencode(query),
                url_parts.fragment,
            )
        )

    def _extract_detail_url(self, row, response):
        discovery = self.config.get("discovery", {})
        selector = discovery.get("detail_link_selector")
        attribute = discovery.get("detail_link_attribute", "href")

        if not selector:
            return None

        if attribute == "text":
            href = row.css(f"{selector}::text").get()
        else:
            href = row.css(f"{selector}::attr({attribute})").get()

        href = href.strip() if href else ""
        return response.urljoin(href) if href and href != "#" else None

    def _extract_fields(
        self,
        node,
        fields_config: dict[str, Any],
    ):
        extracted_fields = {}

        for field_name, field_config in fields_config.items():
            nested_fields = field_config.get("fields")

            if isinstance(nested_fields, dict) and nested_fields:
                extracted_fields[field_name] = (
                    self._extract_object_list(
                        node=node,
                        field_name=field_name,
                        field_config=field_config,
                    )
                )
            else:
                extracted_fields[field_name] = self._extract_value(
                    node=node,
                    field_config=field_config,
                )

        return extracted_fields

    def _extract_object_list(
        self,
        node,
        field_name: str,
        field_config: dict[str, Any],
    ):
        item_selector = field_config.get("selector")
        selector_type = str(
            field_config.get("selector_type", "css")
        ).strip().lower()

        item_fields = field_config.get("fields")

        if not item_selector:
            raise ValueError(
                f"selector is required for nested field: {field_name}"
            )

        if selector_type == "xpath":
            item_nodes = node.xpath(item_selector)

        elif selector_type == "css":
            item_nodes = node.css(item_selector)

        else:
            raise ValueError(
                f"Unsupported selector_type for nested field "
                f"'{field_name}': {selector_type}"
            )

        extracted_items = []

        for item_node in item_nodes:
            item = self._extract_fields(
                node=item_node,
                fields_config=item_fields,
            )

            has_meaningful_value = any(
                value not in (None, "", [], {})
                for value in item.values()
            )

            if has_meaningful_value:
                extracted_items.append(item)

        return extracted_items

    def _extract_value(self, node, field_config):
        selector = field_config.get("selector")
        selector_type = field_config.get("selector_type", "css")
        multiple = field_config.get("multiple", False)
        value_type = field_config.get("value", "text")
        join = field_config.get("join")

        if value_type in {"sibling_text", "sibling_lines"}:
            values = self._extract_sibling_text_values(
                node=node,
                field_config=field_config,
            )

        elif selector_type == "xpath":
            values = node.xpath(selector).getall()

            if "@href" in selector or "@src" in selector:
                values = [
                    urljoin(self.current_url, value) if value else value
                    for value in values
                ]

        elif selector_type == "css":
            if value_type == "text":
                values = node.css(f"{selector}::text").getall()

            elif value_type == "attribute":
                attribute = field_config.get("attribute")

                value = node.css(selector).attrib.get(attribute)

                if value and attribute in ["src", "href"]:
                    value = urljoin(self.current_url, value)

                values = [value] if value else []

            else:
                values = node.css(selector).getall()

        else:
            raise ValueError(f"Unsupported selector_type: {selector_type}")

        cleaned_values = [self._clean_text(value) for value in values]
        cleaned_values = [value for value in cleaned_values if value]

        sibling_pattern = field_config.get("sibling_pattern")
        if sibling_pattern:
            matcher = re.compile(sibling_pattern)
            cleaned_values = [
                value for value in cleaned_values
                if matcher.search(value)
            ]

        sibling_index = field_config.get("sibling_index")
        if sibling_index is not None:
            index = int(sibling_index)
            cleaned_values = (
                [cleaned_values[index]]
                if -len(cleaned_values) <= index < len(cleaned_values)
                else []
            )

        if join is not None:
            return join.join(cleaned_values)

        if multiple:
            return cleaned_values

        return cleaned_values[0] if cleaned_values else None

    @staticmethod
    def _extract_sibling_text_values(node, field_config):
        """Extract text lines following an anchor until the next anchor.

        A few official directories represent one person as an anchor followed
        by a variable number of ``<br>``-separated text lines, with several
        people sharing the same table cell.  A normal row selector cannot
        represent that shape without mixing one person's lines into the next
        person's record.  This config-driven value mode keeps the generic
        spider source-agnostic while allowing the anchor to be the record
        boundary.
        """
        root = getattr(node, "root", None)
        if root is None:
            return []

        values = []

        if getattr(root, "tail", None):
            values.append(root.tail)

        for sibling in root.itersiblings():
            tag = sibling.tag
            if isinstance(tag, str):
                tag = tag.rsplit("}", 1)[-1].lower()
            else:
                # lxml exposes HTML comments as sibling nodes too.  They are
                # not XML elements and therefore do not support itertext().
                # Preserve any tail text after the comment, then continue.
                if getattr(sibling, "tail", None):
                    values.append(sibling.tail)
                continue

            if tag == "a":
                break

            parts = []
            if tag != "br":
                parts.extend(sibling.itertext())
            if getattr(sibling, "tail", None):
                parts.append(sibling.tail)

            value = " ".join(" ".join(parts).split()).strip()
            if value:
                values.append(value)

        return values

    def _extract_record_id(self, detail_url, list_data):
        record_config = self.config.get("record_id", {})
        strategy = record_config.get("strategy")

        if strategy == "field":
            value = list_data.get(record_config.get("source"))
            if value and record_config.get("hash", False):
                normalized = " ".join(str(value).split()).upper()
                return hashlib.sha256(normalized.encode("utf-8")).hexdigest() if normalized else None
            return str(value).strip() if value else None

        if strategy == "url_regex":
            pattern = record_config.get("pattern")

            if not pattern:
                return None

            match = re.search(pattern, detail_url)

            return match.group(1) if match else None

        raise ValueError(f"Unsupported record_id strategy: {strategy}")

    def _extract_attachments(self, response, detail_url):
        attachments = []

        detail_type = "DETAIL_PAGE"
        selector_configs = []

        for config in self.config.get("attachments", []):
            if config.get("role") == "detail_page" or config.get("type") == "DETAIL_PAGE":
                detail_type = config.get("type", "DETAIL_PAGE")
            else:
                selector_configs.append(config)

        attachments.append(
            {
                "type": detail_type,
                "url": detail_url,
            }
        )

        for config in selector_configs:
            selector = config.get("selector")

            if not selector:
                continue

            attribute = config.get(
                "attribute",
                "src",
            )

            if config.get("multiple"):
                seen = set()

                for node in response.css(selector):
                    url = node.attrib.get(attribute)

                    if not url or url in seen:
                        continue

                    seen.add(url)

                    attachment = {
                        "type": config["type"],
                        "url": response.urljoin(url),
                    }

                    metadata = self._extract_attachment_metadata(
                        node, config.get("metadata")
                    )

                    if metadata:
                        attachment["metadata"] = metadata

                    attachments.append(attachment)

                continue

            url = response.css(
                selector
            ).attrib.get(attribute)

            if url:
                attachments.append(
                    {
                        "type": config["type"],
                        "url": response.urljoin(url),
                    }
                )

        return attachments

    def _extract_attachment_metadata(self, node, metadata_config):
        """Per-attachment metadata from a node's attributes; a rule's optional
        `pattern` keeps the value only when it matches (e.g. a photo date)."""
        if not metadata_config:
            return None

        metadata = {}

        for key, spec in metadata_config.items():
            attribute = spec.get("attribute")
            value = self._clean_text(node.attrib.get(attribute)) if attribute else None

            pattern = spec.get("pattern")

            if value and pattern:
                match = re.search(pattern, value)
                value = (
                    (match.group(1) if match.groups() else match.group(0))
                    if match
                    else None
                )

            if value:
                metadata[key] = value

        return metadata or None

    @staticmethod
    def _clean_text(value):
        return " ".join(value.split()).strip() if value is not None else None
