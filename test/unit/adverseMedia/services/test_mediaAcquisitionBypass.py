import os

from pathlib import Path
from unittest.mock import (
    MagicMock,
)
from types import SimpleNamespace

import pytest


pytest.importorskip(
    "boto3",
    reason=(
        "Full pipeline stack "
        "(boto3) not installed"
    ),
)

os.environ.setdefault(
    "DB_PASSWORD",
    "test_dummy",
)

os.environ.setdefault(
    "STORAGE_SECRET_KEY_INGESTION",
    "test_dummy",
)


from services.adverseMediaPipeline import (  # noqa: E402
    mediaAcquisitionService as module,
)


pytestmark = pytest.mark.unit


def _browser_source(queries=False):
    return {
        "source_name": "GENERIC", "dataset_name": "GENERIC_NEWS",
        "url": "https://archive.example/alpha",
        "acquisition": {"fetch_strategy": "saved_html", "allow_partial_listings": True},
        "bypass_config": {"actions": [{"action": "save_paginated_html", "pagination_type": "next_link"}]},
        "discovery": {
            "strategy": "list_detail", "policy": "stop_after_known", "threshold": 2,
            "pagination": {"type": "none"}, "skip_known_details": True,
            "archive_urls": ["https://archive.example/alpha", "https://archive.example/beta"],
            "article": {"link_selector": "section.entry a" if queries else "a.item"},
        },
        "extraction": {"SourceRecordId": {"source": "response_url", "extraction": {
            "strategy": "regex", "pattern": r"[?&]id=([^&]+)" if queries else r"/article/([^/]+)$",
        }}},
        "identity": {"record_key": {"fields": ["source_name", "dataset_name", "SourceRecordId"]}},
    }


def _listing(ids, queries=False):
    links = "".join(f'<a class="item" href="{("/story?id=" if queries else "/article/") + key}">{key}</a>'
                    for key in ids)
    return '<section class="entry">' + links + '</section>'


def _mock_browser_collection(monkeypatch, tmp_path, pages):
    from ingestion.bypassCollector.collector import BypassCollectionResult
    from services.adverseMediaPipeline import mediaDiscoveryService, mediaTodoService

    observed = []

    def known(**kwargs):
        key = kwargs["record_key"].split("|")[-1]
        if key == "bad":
            raise RuntimeError("identity lookup unavailable")
        return key.startswith("known")

    monkeypatch.setattr(mediaDiscoveryService, "exists_by_record_key", known)
    monkeypatch.setattr(module, "connection_pool", MagicMock())
    monkeypatch.setattr(module, "ROOT_DIR", tmp_path)

    def collect(config, *, allow_partial, page_callback):
        assert mediaTodoService.load_items(config["dataset_name"])
        seen = []
        for url, html in pages[config["url"]]:
            observed.append(url)
            seen.append(html)
            if page_callback is not None and not page_callback(url, html):
                break
        path = tmp_path / (str(len(observed)) + ".html")
        path.write_text("".join(seen), encoding="utf-8")
        return BypassCollectionResult(file_path=path, page_count=len(seen))

    monkeypatch.setattr(module, "BypassCollector", lambda **kwargs: SimpleNamespace(collect_result=collect))
    crawl = MagicMock(return_value=module.CrawlResult(
        source_file_path=None, records=[], record_count=0, discovered_count=0, completed_safely=True,
    ))
    monkeypatch.setattr(module, "crawl", crawl)
    return observed, crawl


@pytest.mark.parametrize("queries", [False, True])
def test_incremental_boundary_reuses_parser_for_different_layouts(monkeypatch, tmp_path, queries):
    from services.adverseMediaPipeline import mediaTodoService

    config = _browser_source(queries)
    alpha, beta = config["discovery"]["archive_urls"]
    pages = {
        alpha: [(alpha, _listing(["new", "known1"], queries)),
                (alpha + "/page/2", _listing(["known2", "beyond"], queries)),
                (alpha + "/page/3", _listing(["never"], queries))],
        beta: [(beta, _listing(["known3"], queries)),
               (beta + "/page/2", _listing(["known4"], queries))],
    }
    observed, crawl = _mock_browser_collection(monkeypatch, tmp_path, pages)
    old = {"kind": "listing_continuation", "record_key": "historical",
           "archive_url": alpha, "url": alpha + "/page/50"}
    mediaTodoService.queue_items(config["dataset_name"], [old])
    module.MediaAcquisitionService._crawl_source(
        source_config=config, source_id=1, dataset_id=2, stop_after_known=True,
        known_threshold=2, source_name=config["source_name"], dataset_name=config["dataset_name"],
        source_url=alpha, mode="INCREMENTAL",
    )
    assert observed == [alpha, alpha + "/page/2", beta, beta + "/page/2"]
    task = crawl.call_args.kwargs["task"]
    selected = [item for snapshot in task.saved_listing_discovery.values() for item in snapshot["detail_items"]]
    assert [item["source_record_id"] for item in selected] == ["new"]
    assert all(snapshot["summary"]["known_count"] == 2 for snapshot in task.saved_listing_discovery.values())
    assert not crawl.call_args.kwargs["discovery_service"].stop_after_known
    remaining = mediaTodoService.load_items(config["dataset_name"])
    assert old in remaining
    assert sum(item["kind"] == "listing_segment" for item in remaining) == 2


def test_identity_failure_cannot_stop_later_on_same_page(monkeypatch, tmp_path):
    config = _browser_source()
    url = config["url"]
    config["discovery"]["archive_urls"] = [url]
    pages = {url: [(url, _listing(["bad", "known1", "known2"])),
                   (url + "/page/2", _listing(["new"]))]}
    observed, crawl = _mock_browser_collection(monkeypatch, tmp_path, pages)
    module.MediaAcquisitionService._crawl_source(
        source_config=config, source_id=1, dataset_id=2, stop_after_known=True,
        known_threshold=2, source_name=config["source_name"], dataset_name=config["dataset_name"],
        source_url=url, mode="INCREMENTAL",
    )
    assert observed == [url, url + "/page/2"]
    # The original HTML is rediscovered instead of trusting an incomplete selection.
    assert crawl.call_args.kwargs["task"].saved_listing_discovery == {}


@pytest.mark.parametrize("mode", ["INITIAL", "RETRY"])
def test_initial_and_historical_recovery_never_stop_at_known_boundary(monkeypatch, tmp_path, mode):
    from services.adverseMediaPipeline import mediaTodoService

    config = _browser_source()
    archive = config["url"]
    config["discovery"]["archive_urls"] = [archive]
    start = archive if mode == "INITIAL" else archive + "/page/50"
    pages = {start: [(start, _listing(["known1", "known2"])),
                     (archive + "/page/51", _listing(["new"]))]}
    observed, crawl = _mock_browser_collection(monkeypatch, tmp_path, pages)
    work = None
    if mode == "RETRY":
        work = [{"kind": "listing_continuation", "record_key": "historical",
                 "archive_url": archive, "url": start}]
        mediaTodoService.queue_items(config["dataset_name"], work)
    module.MediaAcquisitionService._crawl_source(
        source_config=config, source_id=1, dataset_id=2, stop_after_known=False,
        known_threshold=2, source_name=config["source_name"], dataset_name=config["dataset_name"],
        source_url=archive, mode=mode, listing_items=work,
    )
    assert observed == [start, archive + "/page/51"]
    assert crawl.call_args.kwargs["task"].saved_listing_discovery == {}
    assert all(item["kind"] != "listing_continuation" for item in mediaTodoService.load_items(config["dataset_name"]))


def _mock_database(
    monkeypatch,
):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value.__enter__.return_value = (
        cursor
    )

    connection_pool = MagicMock()

    connection_pool.getconn.return_value = (
        connection
    )

    monkeypatch.setattr(
        module,
        "connection_pool",
        connection_pool,
    )

    discovery_service = MagicMock()

    discovery_service_class = MagicMock(
        return_value=discovery_service
    )

    monkeypatch.setattr(
        module,
        "MediaDiscoveryService",
        discovery_service_class,
    )

    return (
        connection,
        connection_pool,
        discovery_service,
        discovery_service_class,
    )


def test_saved_html_media_collects_listing_before_crawl(
    tmp_path,
    monkeypatch,
):
    """
    Protected Media must:

    - run BypassCollector first
    - pass the saved listing to CrawlerTask
    - use fetch_strategy=saved_html
    """

    listing_file = (
        tmp_path
        / "doj_listing.html"
    )

    listing_file.write_text(
        "<html><body>DOJ listing</body></html>",
        encoding="utf-8",
    )

    collector = MagicMock()

    collector.collect.return_value = (
        listing_file
    )

    collector_class = MagicMock(
        return_value=collector
    )

    monkeypatch.setattr(
        module,
        "BypassCollector",
        collector_class,
    )

    (
        connection,
        connection_pool,
        discovery_service,
        discovery_service_class,
    ) = _mock_database(
        monkeypatch
    )

    crawl_result = MagicMock()

    crawl_mock = MagicMock(
        return_value=crawl_result
    )

    monkeypatch.setattr(
        module,
        "crawl",
        crawl_mock,
    )

    source_config = {
        "source_name": "DOJ-PH",
        "dataset_name": "DOJ-PH-NEWS",

        "url": (
            "https://www.doj.gov.ph/"
            "news.html"
        ),

        "acquisition": {
            "type": "crawler",
            "spider": "media",
            "fetch_strategy": (
                "saved_html"
            ),
            "download_method": "BYPASS",
        },

        "bypass_config": {
            "challenge": "cloudflare",

            "actions": [
                {
                    "action": "save_html",
                }
            ],
        },
    }

    result = (
        module.MediaAcquisitionService
        ._crawl_source(
            source_config=source_config,
            source_id=10,
            dataset_id=20,
            stop_after_known=True,
            known_threshold=10,
            source_name="DOJ-PH",
            dataset_name="DOJ-PH-NEWS",
            source_url=source_config[
                "url"
            ],
        )
    )

    assert result is crawl_result

    collector_class.assert_called_once()

    collector.collect.assert_called_once()

    bypass_config_passed = (
        collector.collect.call_args.args[0]
    )

    assert bypass_config_passed[
        "list_name"
    ] == "DOJ-PH-NEWS"

    # The original Media configuration must
    # not be mutated.
    assert "list_name" not in source_config

    crawl_mock.assert_called_once()

    crawler_task = (
        crawl_mock.call_args.kwargs[
            "task"
        ]
    )

    assert (
        crawler_task.fetch_strategy
        == "saved_html"
    )

    assert Path(
        crawler_task.source_file_path
    ) == listing_file.resolve()

    assert (
        crawler_task.source_config
        is source_config
    )

    assert (
        crawl_mock.call_args.kwargs[
            "discovery_service"
        ]
        is discovery_service
    )

    discovery_service_class.assert_called_once()

    connection_pool.putconn.assert_called_once_with(
        connection
    )


def test_direct_media_does_not_run_bypass_collector(
    monkeypatch,
):
    """
    Existing direct Media sources such as NBI
    must not run BypassCollector.
    """

    collector_class = MagicMock()

    monkeypatch.setattr(
        module,
        "BypassCollector",
        collector_class,
    )

    (
        connection,
        connection_pool,
        discovery_service,
        _,
    ) = _mock_database(
        monkeypatch
    )

    crawl_result = MagicMock()

    crawl_mock = MagicMock(
        return_value=crawl_result
    )

    monkeypatch.setattr(
        module,
        "crawl",
        crawl_mock,
    )

    source_config = {
        "source_name": "NBI",
        "dataset_name": (
            "NBI_PRESS_RELEASES"
        ),

        "url": (
            "https://nbi.gov.ph/"
            "press_releases/"
        ),

        "acquisition": {
            "type": "crawler",
            "spider": "media",
            "fetch_strategy": "direct",
            "download_method": "CRAWLER",
        },
    }

    result = (
        module.MediaAcquisitionService
        ._crawl_source(
            source_config=source_config,
            source_id=1,
            dataset_id=2,
            stop_after_known=True,
            known_threshold=10,
            source_name="NBI",
            dataset_name=(
                "NBI_PRESS_RELEASES"
            ),
            source_url=source_config[
                "url"
            ],
        )
    )

    assert result is crawl_result

    collector_class.assert_not_called()

    crawler_task = (
        crawl_mock.call_args.kwargs[
            "task"
        ]
    )

    assert (
        crawler_task.fetch_strategy
        == "direct"
    )

    assert (
        crawler_task.source_file_path
        is None
    )

    assert (
        crawl_mock.call_args.kwargs[
            "discovery_service"
        ]
        is discovery_service
    )

    connection_pool.putconn.assert_called_once_with(
        connection
    )


def test_saved_html_media_requires_bypass_config():
    """
    Invalid protected Media configuration must
    fail before browser or database work.
    """

    source_config = {
        "source_name": "DOJ-PH",
        "dataset_name": "DOJ-PH-NEWS",

        "url": (
            "https://www.doj.gov.ph/"
            "news.html"
        ),

        "acquisition": {
            "type": "crawler",
            "spider": "media",
            "fetch_strategy": (
                "saved_html"
            ),
        },
    }

    with pytest.raises(
        ValueError,
        match="bypass_config",
    ):
        (
            module.MediaAcquisitionService
            ._validate_source_config(
                source_config
            )
        )
