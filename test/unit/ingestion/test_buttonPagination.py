"""Button pagination combines supported items and rejects partial captures."""

from pathlib import Path

import pytest
from lxml import html

from ingestion.bypassCollector.actions.saveAction import SavePaginatedHtmlAction


pytestmark = pytest.mark.unit


class Browser:
    def __init__(self, pages, states):
        self.pages = pages
        self.states = iter(states)
        self.index = 0

    def getHtml(self):
        return self.pages[self.index]

    def evaluateAwait(self, script):
        state = next(self.states)
        if state == "clicked":
            self.index = min(self.index + 1, len(self.pages) - 1)
        return state


def config():
    return {"pagination_type": "next_button", "content_selector": "main",
            "item_selector": "main > article", "next_selector": "button.next",
            "wait_timeout": 0.01, "max_pages": 3, "filename_pattern": "items.html"}


def page(value):
    return f'<html><body><main><article>{value}</article></main><button class="next">Next</button></body></html>'


def test_combines_direct_children_from_each_page(tmp_path):
    context = {"outputDir": tmp_path}
    browser = Browser([page("one"), page("two")], ["clicked", "disabled"])
    assert SavePaginatedHtmlAction().execute(config(), context, browser)
    document = html.fromstring(Path(context["savedFile"]).read_text(encoding="utf-8"))
    assert document.xpath("//main/article/text()") == ["one", "two"]
    assert context["paginationOutcome"] == {"status": "complete", "page_count": 2}


@pytest.mark.parametrize("pages, states, limit", [
    ([page("one")], ["ambiguous"], 3),
    ([page("one")], ["clicked"], 3),
    ([page("one"), page("two"), page("one")], ["clicked", "clicked"], 3),
    ([page("one"), page("two")], ["clicked"], 1),
])
def test_failure_does_not_publish_partial_file(tmp_path, pages, states, limit):
    settings = {**config(), "max_pages": limit}
    context = {"outputDir": tmp_path}
    assert not SavePaginatedHtmlAction().execute(settings, context, Browser(pages, states))
    assert "savedFile" not in context
    assert list(tmp_path.iterdir()) == []
