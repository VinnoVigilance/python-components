from unittest.mock import (
    MagicMock,
    patch,
)

import pytest

from ingestion.crawler.crawler import (
    crawl_source,
)
from ingestion.crawler.models import (
    CrawlerTask,
)
from ingestion.crawler.spiders.mediaSpider import (
    MediaSpider,
)
from ingestion.crawler.spiders.savedHtmlMediaSpider import (
    SavedHtmlMediaSpider,
)
from ingestion.crawler.spiders.savedHtmlSpider import (
    SavedHtmlSpider,
)


pytestmark = pytest.mark.unit


def _direct_task_with_legacy_browser_option(tmp_path):
    config = {
        "dataset_code": "EXAMPLE_NEWS",
        "acquisition": {"spider": "media", "fetch_strategy": "direct",
                        "detail_fetch_strategy": "browser"},
        "discovery": {"strategy": "listing_groups", "groups": [
            {"url": "https://example.test/news", "link_selector": "article a"},
        ]},
    }
    return CrawlerTask(url="https://example.test/news", dataset_code="EXAMPLE_NEWS",
                       source_config=config,
                       download_dir=str(tmp_path))


def test_legacy_browser_option_does_not_override_direct_media_strategy(tmp_path):
    task = _direct_task_with_legacy_browser_option(tmp_path)
    spider, _, result = _run_crawler_without_starting_scrapy(task, MagicMock())
    assert spider is MediaSpider
    assert result.source_file_path is None


@pytest.mark.parametrize("discovery", [
    {"strategy": "list_detail"},
    {"strategy": "listing_groups", "groups": []},
    {"strategy": "listing_groups", "parallel_groups": True,
     "groups": [{"url": "https://example.test/news", "link_selector": "a"}]},
    {"strategy": "listing_groups", "groups": [{"detail_urls": ["https://example.test/article"]}]},
    {"strategy": "listing_groups", "groups": [
        {"url": "https://example.test/news", "link_selector": "a", "include_page": True}]},
])
def test_direct_media_discovery_is_not_subject_to_browser_group_restrictions(tmp_path, discovery):
    task = _direct_task_with_legacy_browser_option(tmp_path)
    task.source_config["discovery"] = discovery
    spider, process, result = _run_crawler_without_starting_scrapy(task, MagicMock())
    assert spider is MediaSpider
    process.crawl.assert_called_once()
    assert result.source_file_path is None


def test_saved_html_media_still_requires_saved_input_or_detail_retries(tmp_path):
    task = _direct_task_with_legacy_browser_option(tmp_path)
    task.source_config["acquisition"]["fetch_strategy"] = "saved_html"
    with patch("ingestion.crawler.crawler.CrawlerProcess") as process:
        with pytest.raises(ValueError, match="requires a saved listing or detail_items"):
            crawl_source(task, discovery_service=MagicMock())
        process.assert_not_called()


def _run_crawler_without_starting_scrapy(
    task,
    discovery_service=None,
    complete_listing=False,
):
    """
    Run crawler orchestration while mocking
    CrawlerProcess so no real spider or network
    request is started.
    """

    settings = MagicMock()
    process = MagicMock()
    if complete_listing:
        def finish_listing():
            process.crawl.call_args.kwargs["pagination_state"]["complete"] = True

        process.start.side_effect = finish_listing

    with (
        patch(
            (
                "ingestion.crawler.crawler."
                "get_project_settings"
            ),
            return_value=settings,
        ),
        patch(
            (
                "ingestion.crawler.crawler."
                "CrawlerProcess"
            ),
            return_value=process,
        ),
    ):
        result = crawl_source(
            task=task,
            discovery_service=(
                discovery_service
            ),
        )

    selected_spider = (
        process.crawl.call_args.args[0]
    )

    return (
        selected_spider,
        process,
        result,
    )


def test_direct_media_still_uses_media_spider(
    tmp_path,
):
    """
    Existing direct Media sources such as NBI
    must continue using MediaSpider.
    """

    source_config = {
        "dataset_code": (
            "NBI_PRESS_RELEASES"
        ),
        "url": (
            "https://nbi.gov.ph/"
            "press_releases/"
        ),

        "acquisition": {
            "spider": "media",
            "fetch_strategy": "direct",
        },
    }

    task = CrawlerTask(
        url=source_config["url"],
        dataset_code=source_config["dataset_code"],
        source_config=source_config,
        download_dir=str(tmp_path),
    )

    discovery_service = MagicMock()

    (
        selected_spider,
        process,
        result,
    ) = _run_crawler_without_starting_scrapy(
        task=task,
        discovery_service=(
            discovery_service
        ),
    )

    assert selected_spider is MediaSpider

    crawl_kwargs = (
        process.crawl.call_args.kwargs
    )

    assert crawl_kwargs[
        "discovery_service"
    ] is discovery_service

    assert crawl_kwargs[
        "source_config"
    ] is source_config

    assert result.source_file_path is None


def test_saved_html_media_uses_saved_html_media_spider(
    tmp_path,
):
    """
    Protected Media sources must use
    SavedHtmlMediaSpider.
    """

    listing_file = (
        tmp_path
        / "doj_listing.html"
    )

    listing_file.write_text(
        "<html><body>DOJ</body></html>",
        encoding="utf-8",
    )

    source_config = {
        "dataset_code": "DOJ_PH_NEWS",
        "url": (
            "https://www.doj.gov.ph/"
            "news.html"
        ),

        "acquisition": {
            "spider": "media",
            "fetch_strategy": (
                "saved_html"
            ),
        },
    }

    task = CrawlerTask(
        url=source_config["url"],
        dataset_code=source_config["dataset_code"],
        source_config=source_config,
        source_file_path=str(
            listing_file
        ),
        download_dir=str(tmp_path),
    )

    discovery_service = MagicMock()

    (
        selected_spider,
        process,
        result,
    ) = _run_crawler_without_starting_scrapy(
        task=task,
        discovery_service=(
            discovery_service
        ),
    )

    assert (
        selected_spider
        is SavedHtmlMediaSpider
    )

    crawl_kwargs = (
        process.crawl.call_args.kwargs
    )

    assert crawl_kwargs[
        "discovery_service"
    ] is discovery_service

    assert crawl_kwargs[
        "task"
    ] is task

    # The listing itself is not returned as a
    # Media detail file.
    assert result.source_file_path is None


def test_saved_html_watchlist_still_uses_existing_spider(
    tmp_path,
):
    """
    Existing Watchlist sources must continue
    using the original SavedHtmlSpider.
    """

    listing_file = (
        tmp_path
        / "watchlist_listing.html"
    )

    listing_file.write_text(
        "<html><body>Watchlist</body></html>",
        encoding="utf-8",
    )

    crawler_config = {
        "fetch_strategy": "saved_html",

        # No acquisition.spider=media means this
        # remains a Watchlist crawler.
        "record_mode": "list_detail",
    }

    task = CrawlerTask(
        url=(
            "https://example.test/"
            "watchlist"
        ),
        dataset_code="TEST_WATCHLIST",
        source_config=crawler_config,
        source_file_path=str(
            listing_file
        ),
        download_dir=str(tmp_path),
    )

    (
        selected_spider,
        process,
        result,
    ) = _run_crawler_without_starting_scrapy(
        task=task,
        complete_listing=True,
    )

    assert selected_spider is SavedHtmlSpider

    crawl_kwargs = (
        process.crawl.call_args.kwargs
    )

    assert crawl_kwargs[
        "crawler_config"
    ] is crawler_config

    assert (
        "discovery_service"
        not in crawl_kwargs
    )

    assert result.source_file_path == str(
        listing_file
    )


def test_saved_html_watchlist_rejects_an_incomplete_listing(tmp_path):
    listing_file = tmp_path / "watchlist_listing.html"
    listing_file.write_text("<html></html>", encoding="utf-8")
    task = CrawlerTask(
        url="https://example.test/watchlist",
        dataset_code="TEST_WATCHLIST",
        source_config={"fetch_strategy": "saved_html", "record_mode": "list_detail"},
        source_file_path=str(listing_file),
        download_dir=str(tmp_path),
    )

    with pytest.raises(RuntimeError, match="Incomplete listing"):
        _run_crawler_without_starting_scrapy(task=task)
