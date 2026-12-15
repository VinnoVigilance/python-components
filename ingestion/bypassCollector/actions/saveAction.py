"""
Saving actions for the bypass collector.
"""

import base64
import hashlib
import json
import logging
import re
import time

from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import Any, Dict
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit

import pdfplumber

from ingestion.bypassCollector.actions.baseAction import BaseAction


logger = logging.getLogger(__name__)


class SaveHtmlAction(BaseAction):
    """Save the browser DOM, or an opt-in self-contained image snapshot."""

    def execute(
        self,
        actionConfig: Dict[str, Any],
        context: Dict[str, Any],
        engine: Any,
    ) -> bool:
        if "embed_images" in actionConfig:
            return self._save_embedded_images(actionConfig, context, engine)

        html = engine.getHtml()

        if not html:
            logger.error("No HTML to save")
            return False

        filename = self._buildFilename(actionConfig, context)

        outputDir = actionConfig.get(
            "outputDir",
            context.get("outputDir", Path("data/downloads")),
        )

        filepath = Path(outputDir) / filename
        filepath.parent.mkdir(parents=True, exist_ok=True)

        try:
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(html)

            logger.info(f"HTML saved: {filepath}")
            context["savedFile"] = str(filepath)
            return True

        except Exception as e:
            logger.error(
                f"Failed to save HTML: {type(e).__name__}: {e}"
            )
            return False

    def _save_embedded_images(self, actionConfig, context, engine) -> bool:
        """Capture a selected content section and original image bytes atomically.

        The output has stable content: no capture times, filenames or browser
        scripts. A failed image prevents publication of the whole snapshot.
        """
        import copy
        import tempfile
        from html import escape
        from uuid import uuid4

        from lxml import html as lxml_html
        from PIL import Image

        from ingestion.bypassCollector.browserBinaryDownload import fetch_browser_binary
        from ingestion.urlResolver.htmlImageResolver import resolve_image_from_html

        context.pop("savedFile", None)
        part_path = None
        try:
            settings = actionConfig["embed_images"]
            if not isinstance(settings, dict):
                raise ValueError("embed_images must be an object.")
            allowed = {"content_selector", "expected_count", "timeout_seconds"}
            if set(settings) - allowed:
                raise ValueError("Unknown embed_images settings.")
            selector = settings.get("content_selector")
            if not isinstance(selector, str) or not selector.strip():
                raise ValueError("embed_images.content_selector must be a CSS selector.")
            count = settings.get("expected_count")
            timeout = settings.get("timeout_seconds", 30)
            if type(count) is not int or not 1 <= count <= 100:
                raise ValueError("embed_images.expected_count must be between 1 and 100.")
            if type(timeout) is not int or timeout < 1:
                raise ValueError("embed_images.timeout_seconds must be a positive integer.")

            markup = engine.getHtml()
            if not markup:
                raise ValueError("Browser returned empty HTML.")
            page_url = engine.getCurrentUrl() or context.get("url")
            root = lxml_html.fromstring(markup)
            sections = root.cssselect(selector)
            if len(sections) != 1:
                raise ValueError("Content selector must match exactly one section.")
            nodes = sections[0].xpath(".//img")
            if len(nodes) != count:
                raise ValueError(f"Found {len(nodes)} images; expected {count}.")

            assets = []
            for node in nodes:
                selected = resolve_image_from_html(markup, page_url, {
                    "selector_type": "xpath",
                    "selector": root.getroottree().getpath(node),
                    "prefer": "largest_srcset",
                })
                assets.append((selected, " ".join((node.get("alt") or "").split())))
            urls = [selected.url for selected, _ in assets]
            if len(set(urls)) != count:
                raise ValueError("Content contains duplicate image URLs.")

            clean = copy.deepcopy(sections[0])
            for element in clean.xpath(".//script | .//style | .//noscript"):
                element.drop_tree()
            source_text = " ".join(clean.text_content().split())

            options = json.dumps({"selector": selector, "urls": urls,
                                  "timeoutMs": timeout * 1000})
            loaded = engine.evaluateAwait("""(async function(options) {
                const sections = document.querySelectorAll(options.selector);
                if (sections.length !== 1) throw new Error('Content section changed');
                const images = Array.from(sections[0].querySelectorAll('img'));
                if (images.length !== options.urls.length) throw new Error('Image count changed');
                images.forEach((img, index) => {
                    img.removeAttribute('srcset');
                    img.removeAttribute('sizes');
                    img.loading = 'eager';
                    img.src = options.urls[index];
                });
                const deadline = Date.now() + options.timeoutMs;
                while (images.some(img => !img.complete || !img.naturalWidth)) {
                    if (Date.now() >= deadline) throw new Error('Content images did not load');
                    await new Promise(resolve => setTimeout(resolve, 250));
                }
                return images.map(img => ({url: img.currentSrc,
                    width: img.naturalWidth, height: img.naturalHeight}));
            })(""" + options + ")")
            if not isinstance(loaded, list) or len(loaded) != count:
                raise ValueError("Browser did not load every content image.")

            captured = []
            total = 0
            mime_types = {"PNG": "image/png", "JPEG": "image/jpeg", "WEBP": "image/webp"}
            for (selected, alt), actual in zip(assets, loaded):
                if not isinstance(actual, dict) or actual.get("url") != selected.url:
                    raise ValueError("Loaded image differs from the selected original.")
                payload, _ = fetch_browser_binary(
                    engine, selected.url, page_url=page_url,
                    timeout_seconds=timeout, cache_mode="force-cache",
                )
                total += len(payload)
                if total > 40_000_000:
                    raise ValueError("Embedded images exceed the 40 MB total limit.")
                with Image.open(BytesIO(payload)) as image:
                    image_format, size = image.format, image.size
                    if image_format not in mime_types or getattr(image, "n_frames", 1) != 1:
                        raise ValueError("Expected a static PNG, JPEG or WEBP image.")
                    if size[0] * size[1] > 40_000_000:
                        raise ValueError("Image exceeds the 40 megapixel limit.")
                    if size != (actual.get("width"), actual.get("height")):
                        raise ValueError("Image dimensions differ from the browser image.")
                    if selected.width_hint is not None and size[0] != selected.width_hint:
                        raise ValueError("Image width differs from the original srcset descriptor.")
                    image.verify()
                with Image.open(BytesIO(payload)) as image:
                    image.load()
                captured.append((selected.url, alt, mime_types[image_format], size, payload))

            title = str(context.get("list_name") or "Source images")
            source_url = str(context.get("url") or page_url)
            lines = ['<!DOCTYPE html>', '<html><head><meta charset="utf-8">',
                     '<meta name="snapshot-format" content="embedded-images-v1">',
                     f'<meta name="source-url" content="{escape(source_url, quote=True)}">',
                     f'<title>{escape(title)}</title></head><body>',
                     f'<h1>{escape(title)}</h1><main data-ocr-images="1">',
                     f'<p data-source-text="1">{escape(source_text)}</p>']
            for index, (url, alt, mime, size, payload) in enumerate(sorted(captured), 1):
                encoded = base64.b64encode(payload).decode("ascii")
                lines.append(
                    f'<figure data-image-index="{index}" data-source-url="{escape(url, quote=True)}">'
                    f'<img alt="{escape(alt, quote=True)}" width="{size[0]}" height="{size[1]}" '
                    f'src="data:{mime};base64,{encoded}"></figure>'
                )
            snapshot = ("\n".join(lines) + "\n</main></body></html>\n").encode("utf-8")

            name = Path(self._buildFilename(actionConfig, context))
            if name.name != str(name) or name.suffix.lower() != ".html":
                raise ValueError("Snapshot filename must be an HTML basename.")
            output_dir = Path(actionConfig.get("outputDir", context.get("outputDir", "data/downloads")))
            output_dir.mkdir(parents=True, exist_ok=True)
            filepath = output_dir / f"{name.stem}_{uuid4().hex[:12]}.html"
            with tempfile.NamedTemporaryFile(dir=output_dir, suffix=".part", delete=False) as handle:
                part_path = Path(handle.name)
                handle.write(snapshot)
            part_path.replace(filepath)
            context["savedFile"] = str(filepath)
            logger.info("Self-contained HTML saved: %s; images=%s; bytes=%s", filepath, count, len(snapshot))
            return True
        except Exception:
            logger.exception("Self-contained HTML capture failed")
            return False
        finally:
            if part_path is not None:
                part_path.unlink(missing_ok=True)

    def _buildFilename(
        self,
        actionConfig: Dict[str, Any],
        context: Dict[str, Any],
    ) -> str:
        pattern = actionConfig.get(
            "filename_pattern",
            "{source}_{list}_{timestamp}.html",
        )

        now = datetime.now()

        variables = {
            "source": context.get("source_name", "UNKNOWN"),
            "list": context.get("list_name", "UNKNOWN"),
            "date": now.strftime("%Y%m%d"),
            "time": now.strftime("%H%M%S"),
            "timestamp": now.strftime("%Y%m%d_%H%M%S"),
        }

        filename = pattern

        for key, value in variables.items():
            placeholder = "{" + key + "}"

            if placeholder in filename:
                filename = filename.replace(
                    placeholder,
                    str(value),
                )

        return filename

    def _save_text(
        self,
        text: str,
        actionConfig: Dict[str, Any],
        context: Dict[str, Any],
    ) -> bool:
        import os
        import tempfile

        filename = self._buildFilename(actionConfig, context)

        outputDir = actionConfig.get(
            "outputDir",
            context.get("outputDir", Path("data/downloads")),
        )

        filepath = Path(outputDir) / filename
        filepath.parent.mkdir(parents=True, exist_ok=True)

        temporary_path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=filepath.parent,
                prefix=f".{filepath.name}.", suffix=".tmp", delete=False,
            ) as f:
                temporary_path = Path(f.name)
                f.write(text)
                f.flush()
                os.fsync(f.fileno())
            temporary_path.replace(filepath)

            logger.info(f"HTML saved: {filepath}")
            context["savedFile"] = str(filepath)
            return True

        except Exception as e:
            logger.error(
                f"Failed to save HTML: {type(e).__name__}: {e}"
            )
            return False
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)


class SaveJsonAction(SaveHtmlAction):
    """Fetch JSON using the active browser session."""

    def execute(
        self,
        actionConfig: Dict[str, Any],
        context: Dict[str, Any],
        engine: Any,
    ) -> bool:
        url = actionConfig.get("url", "")

        if not url:
            logger.error("save_json requires a 'url'")
            return False

        text = engine.fetchText(url)

        if not text:
            logger.error("No JSON to save")
            return False

        filename = self._buildFilename(actionConfig, context)

        outputDir = actionConfig.get(
            "outputDir",
            context.get("outputDir", Path("data/downloads")),
        )

        filepath = Path(outputDir) / filename
        filepath.parent.mkdir(parents=True, exist_ok=True)

        try:
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(text)

            logger.info(f"JSON saved: {filepath}")
            context["savedFile"] = str(filepath)
            return True

        except Exception as e:
            logger.error(
                f"Failed to save JSON: {type(e).__name__}: {e}"
            )
            return False


class SavePaginatedHtmlAction(SaveHtmlAction):
    """Collect listing pages into one HTML artifact.

    The default ``pagination_type: query`` retains query-number pagination via
    fetchText. ``next_link`` follows a single anchor's href through the existing
    browser navigation/challenge handler, preserving its session across pages.

    Next-link options: next_selector (CSS by default, or next_selector_type:
    xpath), content_selector (CSS; one or more listing containers), wait_selector
    (CSS), wait_timeout (seconds; default 120), delay_seconds (default 0), and
    max_pages (default 50, including the first page). Optional item_link_selector
    (CSS) validates article links and detects repeated listings independently of
    changing ads or navigation markup. Relative links become absolute per page.
    page_attempts (default 1) bounds navigation/listing-read attempts per URL;
    page_retry_delay_seconds (default 5) delays retries in the same session.

    Next-link mode supports same-origin HTTP(S) anchors with href attributes,
    not JavaScript-only buttons or cross-origin pagination. Missing content,
    ambiguous/invalid next links, repeated pages, navigation failures, and a
    page limit reached before the last page fail without saving partial HTML.
    When the collector opts into partial results, exhausted page-read attempts
    save the validated prefix with a continuation URL and complete=false.
    No next anchor on a valid listing means the archive has ended.
    """

    def execute(
        self,
        actionConfig: Dict[str, Any],
        context: Dict[str, Any],
        engine: Any,
    ) -> bool:
        pagination_type = actionConfig.get("pagination_type", "query")
        if pagination_type == "next_button":
            return self._save_next_button_pages(actionConfig, context, engine)
        if pagination_type == "next_link":
            return self._save_next_link_pages(actionConfig, context, engine)
        if pagination_type != "query":
            logger.error("Unsupported pagination_type: %s", pagination_type)
            return False

        base_url = (
            actionConfig.get("url")
            or context.get("url")
        )

        if not base_url:
            logger.error("save_paginated_html requires a 'url'")
            return False

        page_param = actionConfig.get("page_param", "page")
        start_page = int(actionConfig.get("start_page", 0))
        max_pages = int(actionConfig.get("max_pages", 50))

        first_html = engine.getHtml()

        if not first_html:
            logger.error("No HTML to save")
            return False

        bodies = [self._body_inner(first_html)]
        seen_hashes = {self._hash(bodies[0])}

        for page in range(
            start_page + 1,
            start_page + max_pages,
        ):
            page_url = self._with_page(
                base_url,
                page_param,
                page,
            )

            logger.info(f"Fetching listing page: {page_url}")
            html = engine.fetchText(page_url)

            if not html:
                logger.info(
                    f"Listing page {page} returned no content; stopping."
                )
                break

            body = self._body_inner(html)
            digest = self._hash(body)

            if digest in seen_hashes:
                logger.info(
                    f"Listing page {page} repeats an earlier page; stopping."
                )
                break

            seen_hashes.add(digest)
            bodies.append(body)

        combined = (
            "<!DOCTYPE html>\n<html>\n<body>\n"
            + "\n".join(bodies)
            + "\n</body>\n</html>\n"
        )

        logger.info(f"Combined {len(bodies)} listing page(s)")

        return self._save_text(
            combined,
            actionConfig,
            context,
        )

    def _save_next_button_pages(self, actionConfig, context, engine) -> bool:
        """Capture direct children of a container while a Next button advances.

        CSS selectors identify one container, its direct item children and one
        Next button. The first document is retained, with later items appended
        to that container. An absent or ambiguous control, unchanged or repeated
        items, or a page limit before a disabled Next button fails the capture.
        """
        from copy import deepcopy
        from lxml import html as lxml_html

        context.pop("savedFile", None)
        context.pop("paginationOutcome", None)
        try:
            container_selector = actionConfig["content_selector"]
            item_selector = actionConfig["item_selector"]
            next_selector = actionConfig["next_selector"]
            wait_timeout = float(actionConfig.get("wait_timeout", 30))
            max_pages = int(actionConfig.get("max_pages", 50))
            if not all(isinstance(s, str) and s.strip() for s in
                       (container_selector, item_selector, next_selector)):
                raise ValueError("Button pagination selectors must be nonempty")
            if not 0 < wait_timeout < float("inf") or max_pages < 1:
                raise ValueError("Invalid pagination timeout or page limit")

            def capture():
                raw = engine.getHtml()
                if not raw:
                    raise RuntimeError("Browser returned no HTML")
                document = lxml_html.fromstring(raw)
                containers = document.cssselect(container_selector)
                if len(containers) != 1:
                    raise ValueError("Content selector must match one container")
                items = document.cssselect(item_selector)
                if not items or any(item.getparent() is not containers[0] for item in items):
                    raise ValueError("Item selector must match direct container children")
                signature = self._hash(json.dumps(
                    [lxml_html.tostring(item, encoding="unicode", with_tail=False)
                     for item in items], ensure_ascii=False,
                ))
                return document, containers[0], items, signature

            # The script is a shared browser operation; selectors remain data.
            script = """
                Promise.resolve((() => {
                const nodes = document.querySelectorAll(%s);
                if (nodes.length !== 1) return 'ambiguous';
                const button = nodes[0];
                if (button.disabled || button.getAttribute('aria-disabled') === 'true'
                    || button.classList.contains('disabled')) return 'disabled';
                button.click();
                return 'clicked';
                })())
            """ % json.dumps(next_selector)
            document, container, items, signature = capture()
            seen = {signature}
            page_count = 1
            while True:
                state = engine.evaluateAwait(script)
                if state == "disabled":
                    break
                if state != "clicked":
                    raise RuntimeError("Next button is missing, ambiguous or unavailable")
                if page_count >= max_pages:
                    raise RuntimeError("Page limit reached before pagination ended")
                deadline = time.monotonic() + wait_timeout
                while True:
                    next_document, next_container, next_items, next_signature = capture()
                    if next_signature != signature:
                        break
                    if time.monotonic() >= deadline:
                        raise RuntimeError("Next button did not change listing items")
                    time.sleep(0.25)
                if next_signature in seen:
                    raise RuntimeError("Repeated listing page")
                for item in next_items:
                    container.append(deepcopy(item))
                seen.add(next_signature)
                signature = next_signature
                page_count += 1

            combined = lxml_html.tostring(document, encoding="unicode", doctype="<!DOCTYPE html>")
            if not self._save_text(combined, actionConfig, context):
                return False
            context["paginationOutcome"] = {"status": "complete", "page_count": page_count}
            logger.info("Combined %s button-paginated pages", page_count)
            return True
        except Exception:
            logger.exception("Button pagination failed; no partial artifact saved")
            return False

    def _save_next_link_pages(self, actionConfig, context, engine) -> bool:
        from html import escape
        from uuid import uuid4

        from lxml import html as lxml_html
        from lxml.etree import ParserError
        from parsel import Selector

        context.pop("savedFile", None)
        context.pop("paginationOutcome", None)
        try:
            next_selector = actionConfig["next_selector"]
            selector_type = actionConfig.get("next_selector_type", "css")
            content_selector = actionConfig["content_selector"]
            item_selector = actionConfig.get("item_link_selector")
            wait_selector = actionConfig["wait_selector"]
            wait_timeout = int(actionConfig.get("wait_timeout", 120))
            max_pages = int(actionConfig.get("max_pages", 50))
            delay = float(actionConfig.get("delay_seconds", 0))
            page_attempts = int(actionConfig.get("page_attempts", 1))
            retry_delay = float(actionConfig.get("page_retry_delay_seconds", 5))
            if selector_type not in {"css", "xpath"}:
                raise ValueError("next_selector_type must be css or xpath")
            if not all((next_selector, content_selector, wait_selector)):
                raise ValueError("Next, content, and wait selectors must not be empty")
            if max_pages < 1 or wait_timeout < 1 or delay < 0:
                raise ValueError("Invalid pagination limit, wait timeout, or delay")
            if page_attempts < 1 or not 0 <= retry_delay < float("inf"):
                raise ValueError("Invalid page attempts or retry delay")

            initial_url = engine.getCurrentUrl() or context.get("url")
            origin = urlsplit(initial_url)
            if origin.scheme not in {"http", "https"} or not origin.netloc:
                raise ValueError("Next-link pagination requires an HTTP(S) page")

            bodies, seen_urls, seen_hashes = [], set(), set()
            destination_url = initial_url
            continuation_url = None
            failure_reason = None
            while True:
                for attempt in range(1, page_attempts + 1):
                    try:
                        logger.info("Reading listing %s, attempt %s/%s",
                                    destination_url, attempt, page_attempts)
                        if bodies or attempt > 1:
                            if not engine.navigate(destination_url):
                                raise RuntimeError("Listing navigation failed")
                        if not engine.waitForElement(wait_selector, wait_timeout):
                            raise RuntimeError("Listing did not become ready")
                        page_url = engine.getCurrentUrl()
                        if not page_url:
                            raise RuntimeError("Listing URL is unavailable")
                        page_origin = urlsplit(page_url)
                        if (page_origin.scheme, page_origin.netloc) != (origin.scheme, origin.netloc):
                            raise ValueError("Pagination navigation left the initial origin")
                        if page_url in seen_urls:
                            raise ValueError("Repeated listing URL: " + page_url)
                        raw_html = engine.getHtml()
                        if not raw_html:
                            raise RuntimeError("No listing HTML")
                        document = lxml_html.fromstring(raw_html)
                        document.make_links_absolute(page_url, resolve_base_href=True)
                        selector = Selector(root=document, type="html")
                        containers = selector.css(content_selector)
                        if not containers:
                            raise RuntimeError("Missing listing content")
                        if item_selector:
                            items = selector.css(item_selector)
                            hrefs = [item.attrib.get("href", "").strip() for item in items]
                            if not hrefs or not all(hrefs):
                                raise RuntimeError("Missing listing item links")
                            signature = json.dumps(hrefs)
                        else:
                            signature = "".join(container.get() for container in containers)
                        break
                    except (RuntimeError, ParserError) as error:
                        logger.warning("Listing %s failed attempt %s/%s; retaining %s pages: %s",
                                       destination_url, attempt, page_attempts, len(bodies), error)
                        if attempt == page_attempts:
                            if not bodies or not context.get("allowPartial", False):
                                raise
                            continuation_url = destination_url
                            failure_reason = f"{type(error).__name__}: {error}"
                            break
                        if retry_delay:
                            time.sleep(retry_delay)
                if continuation_url is not None:
                    break
                digest = self._hash(signature)
                if digest in seen_hashes:
                    raise ValueError("Repeated listing content: " + page_url)

                page_callback = context.get("pageCallback")
                keep_paging = page_callback(page_url, raw_html) if page_callback else True
                if not isinstance(keep_paging, bool):
                    raise ValueError("Page callback must return a boolean")
                next_links = ((selector.xpath(next_selector) if selector_type == "xpath"
                               else selector.css(next_selector)) if keep_paging else [])
                if len(next_links) > 1:
                    raise ValueError("Ambiguous next link: " + page_url)
                next_url = None
                if next_links:
                    href = next_links[0].attrib.get("href", "").strip()
                    if getattr(next_links[0].root, "tag", None) != "a" or not href:
                        raise ValueError("Next selector must select an anchor with href")
                    next_url = urljoin(page_url, href)
                    target = urlsplit(next_url)
                    if ((target.scheme, target.netloc) != (origin.scheme, origin.netloc)
                            or target.username or target.password or target.fragment):
                        raise ValueError("Invalid or cross-origin next URL: " + next_url)
                    if next_url == page_url or next_url in seen_urls:
                        raise ValueError("Repeated next URL: " + next_url)

                content = []
                for container in containers:
                    # These containers are only serialized after next/item discovery.
                    # Remove executable content before combining independent pages.
                    node = container.root
                    for unwanted in node.xpath('.//script | .//style | .//iframe | .//base'):
                        unwanted.drop_tree()
                    content.append(lxml_html.tostring(node, encoding="unicode", with_tail=False))
                bodies.append('<section data-listing-url="' + escape(page_url, quote=True)
                              + '">' + "".join(content) + '</section>')
                seen_urls.add(page_url)
                seen_hashes.add(digest)
                logger.info("Collected listing page %s: %s", len(bodies), page_url)
                if next_url is None:
                    break
                if len(bodies) >= max_pages:
                    raise ValueError("Pagination limit reached before archive end: " + next_url)
                if delay:
                    time.sleep(delay)
                destination_url = next_url

            complete = continuation_url is None
            combined = ('<!DOCTYPE html>\n<html><body><main '
                        'data-bypass-pagination-complete="' + str(complete).lower()
                        + '" data-listing-pages="'
                        + str(len(bodies)) + '">\n' + "\n".join(bodies)
                        + '\n</main></body></html>\n')
            save_config = actionConfig
            if not complete:
                filename = Path(self._buildFilename(actionConfig, context))
                save_config = {
                    **actionConfig,
                    "filename_pattern": str(filename.with_name(
                        f"{filename.stem}_partial_{uuid4().hex}{filename.suffix}"
                    )),
                }
            if not self._save_text(combined, save_config, context):
                return False
            context["paginationOutcome"] = {
                "status": "complete" if complete else "partial",
                "page_count": len(bodies),
                "continuation_url": continuation_url,
                "error": failure_reason,
            }
            logger.info("Combined %s browser listing pages; complete=%s", len(bodies), complete)
            return True
        except Exception:
            logger.exception("Next-link listing collection failed; no partial artifact saved")
            return False

    @staticmethod
    def _body_inner(html: str) -> str:
        match = re.search(
            r"<body[^>]*>(.*)</body>",
            html,
            re.IGNORECASE | re.DOTALL,
        )

        return match.group(1) if match else html

    @staticmethod
    def _hash(text: str) -> str:
        return hashlib.md5(
            text.encode("utf-8")
        ).hexdigest()

    @staticmethod
    def _with_page(
        url: str,
        param: str,
        value: int,
    ) -> str:
        parts = urlsplit(url)
        query = dict(parse_qsl(parts.query))
        query[param] = str(value)

        return urlunsplit(
            (
                parts.scheme,
                parts.netloc,
                parts.path,
                urlencode(query),
                parts.fragment,
            )
        )


class SavePdfAction(SaveHtmlAction):
    """Download and validate a PDF using the active browser session."""

    def execute(
        self,
        actionConfig: Dict[str, Any],
        context: Dict[str, Any],
        engine: Any,
    ) -> bool:
        try:
            url = str(
                actionConfig.get("url") or ""
            ).strip()

            if not url:
                raise ValueError(
                    "save_pdf requires a URL."
                )

            timeout_seconds = int(
                actionConfig.get("timeout_seconds", 60)
            )

            max_bytes = int(
                actionConfig.get(
                    "max_size_bytes",
                    10_000_000,
                )
            )

            if timeout_seconds <= 0 or max_bytes <= 0:
                raise ValueError(
                    "PDF timeout and size limit must be positive."
                )

            download_mode = actionConfig.get("download_mode", "fetch")
            if download_mode == "navigation":
                if url != context.get("url"):
                    raise ValueError("Navigation PDF URL must match the collector URL.")
                result = self._read_navigation_pdf(engine, timeout_seconds, max_bytes)
            elif download_mode == "fetch":
                result = self._fetch_pdf(engine, url, timeout_seconds, max_bytes)
            else:
                raise ValueError(f"Unknown PDF download_mode: {download_mode!r}")

            if isinstance(result, str):
                result = json.loads(result)

            if (
                not isinstance(result, dict)
                or not result.get("ok")
            ):
                error = (
                    result.get("error")
                    if isinstance(result, dict)
                    else (
                        "Browser returned no usable "
                        "download result."
                    )
                )

                raise RuntimeError(error)

            if download_mode == "fetch" and result.get("status") != 200:
                raise ValueError(
                    "PDF response was not HTTP 200."
                )

            payload = (
                result["payload"] if download_mode == "navigation"
                else base64.b64decode(result["base64"], validate=True)
            )

            if (
                not payload
                or len(payload) > max_bytes
                or len(payload) != result.get("size")
            ):
                raise ValueError(
                    "Downloaded PDF size is invalid."
                )

            if not payload.startswith(b"%PDF-"):
                raise ValueError(
                    "Downloaded response is not a PDF."
                )

            with pdfplumber.open(BytesIO(payload)) as pdf:
                if not pdf.pages:
                    raise ValueError(
                        "Downloaded PDF has no pages."
                    )

            file_config = dict(actionConfig)

            file_config.setdefault(
                "filename_pattern",
                "{source}_{list}_{timestamp}.pdf",
            )

            filename = self._buildFilename(
                file_config,
                context,
            )

            output_dir = Path(
                actionConfig.get("outputDir")
                or context.get("outputDir")
                or "data/downloads"
            )

            file_path = output_dir / filename

            file_path.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            temporary_path = file_path.with_suffix(
                file_path.suffix + ".part"
            )

            try:
                temporary_path.write_bytes(payload)
                temporary_path.replace(file_path)

            finally:
                temporary_path.unlink(missing_ok=True)

            context["savedFile"] = str(file_path)

            logger.info(
                "PDF saved: %s; bytes=%d; mode=%s; Content-Type=%s",
                file_path,
                len(payload),
                download_mode,
                result.get("contentType"),
            )

            return True

        except Exception as error:
            logger.error(
                "PDF download failed: %s: %s",
                type(error).__name__,
                error,
            )

            return False

    @staticmethod
    def _fetch_pdf(engine, url, timeout_seconds, max_bytes):
        """Fetch PDF bytes from JavaScript in the active browser session."""
        options = json.dumps({
            "url": url,
            "timeoutMs": timeout_seconds * 1000,
            "maxBytes": max_bytes,
        })

        expression = """
(async function(options) {
    const controller = new AbortController();

    const timer = setTimeout(
        () => controller.abort(),
        options.timeoutMs
    );

    try {
        const target = new URL(options.url, location.href);

        if (target.origin !== location.origin) {
            throw new Error(
                "PDF must be fetched from the same origin."
            );
        }

        const response = await fetch(target.href, {
            credentials: "same-origin",
            cache: "no-store",
            signal: controller.signal
        });

        const contentType = (
            response.headers.get("content-type") || ""
        );

        if (response.status !== 200) {
            throw new Error(
                "PDF request returned HTTP " + response.status +
                "; Content-Type: " + contentType
            );
        }

        const blob = await response.blob();

        if (!blob.size || blob.size > options.maxBytes) {
            throw new Error(
                "Invalid PDF response size: " + blob.size
            );
        }

        const dataUrl = await new Promise((resolve, reject) => {
            const reader = new FileReader();

            reader.onload = () => resolve(reader.result);

            reader.onerror = () => reject(
                new Error("Cannot read PDF bytes.")
            );

            reader.readAsDataURL(blob);
        });

        return JSON.stringify({
            ok: true,
            status: response.status,
            contentType: contentType,
            size: blob.size,
            base64: dataUrl.slice(dataUrl.indexOf(",") + 1)
        });

    } catch (error) {
        return JSON.stringify({
            ok: false,
            error: String(error.message || error)
        });

    } finally {
        clearTimeout(timer);
    }
})(__OPTIONS__)
""".replace("__OPTIONS__", options)

        if getattr(engine.sb, "cdp", None) is not None:
            result = engine.evaluateAwait(expression)

        else:
            driver = engine.sb.driver
            previous_timeout = driver.timeouts.script

            driver.set_script_timeout(
                timeout_seconds + 10
            )

            try:
                result = driver.execute_async_script(
                    "const done = "
                    "arguments[arguments.length - 1];\n"
                    + expression
                    + ".then(done).catch(error => done("
                    + "JSON.stringify({"
                    + "ok: false, error: String(error)"
                    + "})));"
                )

            finally:
                driver.set_script_timeout(
                    previous_timeout
                )
        return result

    @staticmethod
    def _read_navigation_pdf(engine, timeout_seconds, max_bytes):
        """Read a completed file downloaded by this browser's initial navigation."""
        directory = getattr(engine, "downloadDirectory", None)
        if directory is None:
            raise ValueError("Navigation PDF downloads were not enabled before browser startup.")
        directory = Path(directory)
        deadline = time.monotonic() + timeout_seconds
        while time.monotonic() < deadline:
            paths = [path for path in directory.iterdir() if path.is_file()]
            try:
                oversized = any(path.stat().st_size > max_bytes for path in paths)
            except FileNotFoundError:
                continue
            if oversized:
                raise ValueError("Browser PDF download exceeds max_size_bytes.")
            pending = any(
                path.suffix.lower() in {".crdownload", ".tmp", ".part"}
                or path.name.startswith(".org.chromium.")
                for path in paths
            )
            if paths and not pending:
                if len(paths) != 1:
                    raise ValueError("Expected exactly one PDF from browser navigation.")
                try:
                    with paths[0].open("rb") as stream:
                        payload = stream.read(max_bytes + 1)
                except (PermissionError, FileNotFoundError):
                    time.sleep(0.25)
                    continue
                if payload:
                    return {"ok": True, "payload": payload, "size": len(payload)}
            time.sleep(0.25)
        raise TimeoutError(
            "Browser navigation produced no completed PDF download. "
            "Check whether the PDF URL opened a block or challenge page."
        )
