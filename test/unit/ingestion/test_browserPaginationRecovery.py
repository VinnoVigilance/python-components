"""Browser pagination contracts without a browser, network or database."""

from pathlib import Path

import pytest
import yaml

from ingestion.bypassCollector.actions.saveAction import SavePaginatedHtmlAction
from ingestion.bypassCollector.collector import BypassCollector

pytestmark = pytest.mark.unit

BASE = "https://archive.example/news"

INQUIRER = yaml.safe_load((Path(__file__).resolve().parents[3] / "config/mediaSources.yaml").read_text(
    encoding="utf-8"))["sources"]["INQUIRER_NET"]


class Browser:
    def __init__(self, failures=0):
        self.url = BASE
        self.failures = failures
        self.calls = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def navigate(self, url):
        self.calls.append(url)
        if url != BASE and self.failures:
            self.failures -= 1
            return False
        self.url = url
        return True

    def getCurrentUrl(self):
        return self.url

    def waitForElement(self, *args):
        return True

    def getHtml(self):
        page = 2 if self.url.endswith("/page/2") else 1
        next_link = '<a class="next" href="/news/page/2">Next</a>' if page == 1 else ""
        return (f'<html><main><a class="item" href="/article/{page}">{page}</a></main>'
                f'{next_link}</html>')


def setup(tmp_path):
    action = {
        "action": "save_paginated_html", "pagination_type": "next_link",
        "next_selector": "a.next", "content_selector": "main",
        "item_link_selector": "a.item", "wait_selector": "main",
        "wait_timeout": 1, "page_attempts": 3, "page_retry_delay_seconds": 0,
        "delay_seconds": 0, "max_pages": 3, "filename_pattern": "listing.html",
    }
    context = {"url": BASE, "source_name": "OTHER", "list_name": "ARCHIVE",
               "outputDir": tmp_path, "allowPartial": True}
    return action, context


@pytest.mark.parametrize("failures", [1, 2])
def test_retry_same_destination_preserves_previous_page(tmp_path, failures):
    action, context = setup(tmp_path)
    browser = Browser(failures)
    assert SavePaginatedHtmlAction().execute(action, context, browser)
    assert browser.calls == [BASE + "/page/2"] * (failures + 1)
    assert context["paginationOutcome"]["status"] == "complete"
    html = Path(context["savedFile"]).read_text(encoding="utf-8")
    assert '/article/1' in html and '/article/2' in html
    assert context["paginationOutcome"]["page_count"] == 2


def test_exhausted_attempts_save_prefix_and_continuation(tmp_path):
    action, context = setup(tmp_path)
    browser = Browser(3)
    assert SavePaginatedHtmlAction().execute(action, context, browser)
    assert browser.calls == [BASE + "/page/2"] * 3
    outcome = context["paginationOutcome"]
    assert outcome["status"] == "partial"
    assert outcome["continuation_url"] == BASE + "/page/2"
    assert outcome["page_count"] == 1
    html = Path(context["savedFile"]).read_text(encoding="utf-8")
    assert 'data-bypass-pagination-complete="false"' in html
    assert '/article/1' in html and '/article/2' not in html


def test_page_callback_stops_before_next_navigation(tmp_path):
    action, context = setup(tmp_path)
    pages = []
    context["pageCallback"] = lambda url, html: pages.append(url) or False
    browser = Browser()
    assert SavePaginatedHtmlAction().execute(action, context, browser)
    assert pages == [BASE]
    assert browser.calls == []
    assert context["paginationOutcome"]["page_count"] == 1
    assert context["paginationOutcome"]["status"] == "complete"


def test_page_callback_runs_once_per_successful_page_not_per_attempt(tmp_path):
    action, context = setup(tmp_path)
    pages = []
    context["pageCallback"] = lambda url, html: pages.append(url) or True
    assert SavePaginatedHtmlAction().execute(action, context, Browser(2))
    assert pages == [BASE, BASE + "/page/2"]


@pytest.mark.parametrize("allow_partial", [False, True])
def test_collector_keeps_complete_only_callers_compatible(tmp_path, monkeypatch, allow_partial):
    action, _ = setup(tmp_path)
    collector = BypassCollector(outputDir=tmp_path)
    monkeypatch.setattr(collector, "_createEngine", lambda config: Browser(3))
    monkeypatch.setattr(collector, "_cleanupBrowserArtifacts", lambda: None)
    config = {"source_name": "OTHER", "list_name": "ARCHIVE", "url": BASE,
              "bypass_config": {"actions": [action]}}
    result = collector.collect_result(config, allow_partial=allow_partial)
    if allow_partial:
        assert result.status == "partial"
        assert result.file_path.is_file()
        assert result.continuation_url == BASE + "/page/2"
    else:
        assert result is None


@pytest.mark.parametrize("archive", INQUIRER["discovery"]["archive_urls"])
def test_inquirer_yaml_follows_real_archive_url_formats(tmp_path, monkeypatch, archive):
    browser = Browser()
    browser.url = archive
    next_url = archive + "/page/2"
    def html():
        page = 2 if browser.url == next_url else 1
        next_link = f'<div id="ch-more-news"><a href="{next_url}">Next</a></div>' if page == 1 else ""
        return (f'<html><div id="inq-channel-left"><div id="ch-ls-box">'
                f'<div id="ch-ls-head"><h2><a href="https://newsinfo.inquirer.net/{page}/story">'
                f'{page}</a></h2></div></div></div>{next_link}</html>')
    monkeypatch.setattr(browser, "getHtml", html)
    action = {**INQUIRER["bypass_config"]["actions"][-1], "delay_seconds": 0}
    _, context = setup(tmp_path)
    context["url"] = archive
    assert SavePaginatedHtmlAction().execute(action, context, browser)
    assert browser.calls == [next_url]
    assert context["paginationOutcome"]["page_count"] == 2
    saved = Path(context["savedFile"]).read_text(encoding="utf-8")
    assert "https://newsinfo.inquirer.net/1/story" in saved
    assert "https://newsinfo.inquirer.net/2/story" in saved
