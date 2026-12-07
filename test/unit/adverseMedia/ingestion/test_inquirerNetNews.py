"""Inquirer configuration, mapping and archive boundaries with offline HTML."""

import asyncio
from copy import deepcopy
from pathlib import Path
from unittest.mock import MagicMock

import pytest
import yaml
from scrapy.http import HtmlResponse

from ingestion.crawler.models import CrawlerTask
from ingestion.crawler.spiders.mediaSpider import MediaSpider
from services.adverseMediaPipeline.mediaDiscoveryService import MediaDiscoveryService
from services.adverseMediaPipeline.mediaNormalizationService import MediaNormalizationService

pytestmark = pytest.mark.unit
ROOT = Path(__file__).resolve().parents[4]
DATASET = "INQUIRER_NET_NEWS"
BASE = "https://newsinfo.inquirer.net"


@pytest.fixture
def config():
    return yaml.safe_load((ROOT / "config/mediaSources.yaml").read_text(encoding="utf-8"))


@pytest.fixture
def source(config):
    return deepcopy(config["sources"][DATASET])


def article(url, *, bylines=True):
    authors = '<a href="/byline/alice">Alice Example</a><a href="/byline/bob">Bob Example</a>' if bylines else ""
    return HtmlResponse(url, encoding="utf-8", body=f'''<html><head>
        <meta property="og:title" content="Fraud charges filed">
        <meta property="article:published_time" content="Mon, 07 Dec 2026 00:15:00 PST">
        <meta name="author" content="Reuters">
        <meta name="description" content="An excerpt, not a generated summary">
        <meta property="og:image" content="https://example.test/photo.jpg">
        </head><body><div id="art_author">{authors}</div><div id="FOR_target_content">
        <p>Officials filed fraud charges.</p><h2>Investigation</h2>
        <p>READ: <a href="/other">Related story</a></p>
        <p>READ: <a href="/evidence">Evidence</a> remains part of the investigation.</p>
        <ul><li>Evidence item</li></ul><div>Advertisement</div></div></body></html>'''.encode())


@pytest.mark.parametrize("host", ["newsinfo", "business", "globalnation"])
@pytest.mark.parametrize("bylines", [True, False])
def test_article_mapping_for_all_hosts_keeps_body_authors_and_local_date(config, source, host, bylines):
    url = f"https://{host}.inquirer.net/12345/fraud-case"
    raw = MediaSpider(None, source, None, [], None)._extract_record(article(url, bylines=bylines))
    assert raw["SourceRecordId"] == f"{host}.inquirer.net/12345"
    assert raw["date.originalValue"] == "07 Dec 2026"
    assert "Related story" in raw["BodyText"]
    assert "Related story" not in raw["BodyTextPrepared"]
    assert "remains part of the investigation" in raw["BodyTextPrepared"]
    assert "Evidence item" in raw["BodyTextPrepared"]
    assert "Advertisement" not in raw["BodyText"]
    final = MediaNormalizationService(config.get("global", {}), source).normalize(raw)
    assert final["Content"]["BodyOriginalValue"] == raw["BodyText"]
    assert final["Content"]["BodyText"] == raw["BodyTextPrepared"]
    assert not final["Content"].get("Summary")
    assert [a["Name"] for a in final["Authors"]] == (["Alice Example", "Bob Example"] if bylines else ["Reuters"])
    assert final["Dates"][0]["OriginalValue"] == "07 Dec 2026"
    assert final["Publisher"]["Name"] == "INQUIRER.net"


def test_identity_ignores_slug_but_keeps_host(source):
    spider = MediaSpider(None, source, None, [], None)
    ids = [spider._extract_record(article(url))["SourceRecordId"] for url in [
        BASE + "/123/old-slug", BASE + "/123/new-slug",
        "https://business.inquirer.net/123/new-slug",
    ]]
    assert ids[0] == ids[1] != ids[2]


def make_spider(source, monkeypatch, *, incremental=False, groups=1, known=None):
    known = known or set()
    mode = "INCREMENTAL" if incremental else "INITIAL"
    source["discovery"].update(source["discovery_by_mode"][mode])
    source["discovery"]["groups"] = source["discovery"]["groups"][:groups]
    monkeypatch.setattr("services.adverseMediaPipeline.mediaDiscoveryService.exists_by_record_key",
                        lambda **kw: kw["record_key"].rsplit("/", 1)[-1] in known)
    service = MediaDiscoveryService(None, 1, 2, source, incremental,
                                   known_threshold=source["discovery_by_mode"]["INCREMENTAL"]["threshold"])
    service.persist_pending_work = False
    task = CrawlerTask(url=source["url"], source_name="INQUIRER_NET", list_name=DATASET, source_config=source)
    spider = MediaSpider(task, source, MagicMock(), [], service)

    async def first():
        return [r async for r in spider.start()][0]

    return spider, service, asyncio.run(first())


def listing(request, numbers, *, next_page=False, dates=None):
    dates = dates if dates is not None else ["December 07, 2026"] * len(numbers)
    rows = "".join(f'''<div id="ch-ls-box"><div id="ch-ls-head"><h2>
        <a href="{BASE}/{n}/story">Story {n}</a></h2></div>
        <div id="ch-postdate"><span>{date}</span></div></div>''' for n, date in zip(numbers, dates))
    nav = f'<div id="ch-more-news"><a href="?page=2"> Previous </a><a href="{request.url}/page/2"> Next </a></div>' if next_page else ""
    response = HtmlResponse(request.url, body=f'<div id="inq-channel-left">{rows}</div>{nav}'.encode(), encoding="utf-8", request=request)
    return list(request.callback(response, **request.cb_kwargs))


def test_source_contract_has_seven_daily_archives_and_bounded_browser(source):
    assert source["schedule"] == "daily"
    assert not source["enabled"] and not source["active"]
    groups = source["discovery"]["groups"]
    assert len(groups) == len({g["url"] for g in groups}) == 7
    assert {g["url"].split("/")[2] for g in groups} == {
        "newsinfo.inquirer.net", "business.inquirer.net", "globalnation.inquirer.net"}
    settings = source["acquisition"]["crawler_settings"]
    assert settings["transport"] == "browser"
    assert settings["concurrent_requests"] == 1
    assert settings["download_delay"] == 2
    assert settings["retry_times"] == 2
    assert source["discovery_by_mode"]["INCREMENTAL"] == {"policy": "stop_after_known", "threshold": 20}


def test_initial_follows_xpath_next_past_known_until_natural_end(source, monkeypatch):
    _, service, first = make_spider(source, monkeypatch, known={"1", "2"})
    output = listing(first, [1, 2], next_page=True)
    next_request = next(r for r in output if r.callback == first.callback)
    assert next_request.url.endswith("/nation/page/2")
    assert len(output) == 3  # Both known details are fetched during INITIAL.
    assert len(listing(next_request, [3])) == 1
    assert service.reached_source_end
    assert service.get_summary()["completed_safely"]


def test_incremental_twenty_known_per_archive_and_global_dedup(source, monkeypatch):
    numbers = list(range(1, 21))
    _, service, first = make_spider(source, monkeypatch, incremental=True, groups=2,
                                   known={str(n) for n in numbers})
    [second_group] = listing(first, numbers, next_page=True)
    assert second_group.cb_kwargs["index"] == 1
    assert service.consecutive_known_records == 0
    assert listing(second_group, numbers, next_page=True) == []
    summary = service.get_summary()
    assert summary["known_count"] == 20
    assert summary["discovered_count"] == 20
    assert summary["stop_reason"] == "KNOWN_THRESHOLD_REACHED"
    assert summary["completed_safely"] and not service.reached_source_end


def test_new_article_resets_known_streak(source, monkeypatch):
    _, service, first = make_spider(source, monkeypatch, incremental=True,
                                   known={str(n) for n in range(1, 40)})
    output = listing(first, list(range(1, 20)) + [100] + list(range(20, 39)), next_page=True)
    assert any(r.url == BASE + "/100/story" for r in output)
    assert any(r.callback == first.callback for r in output)
    assert service.consecutive_known_records == 19
    assert not service.reached_source_end


@pytest.mark.parametrize("dates", [[""] * 21, ["December 06, 2026"] + ["December 07, 2026"] * 20])
def test_unreliable_dates_disable_incremental_early_stop(source, monkeypatch, dates):
    _, service, first = make_spider(source, monkeypatch, incremental=True,
                                   known={str(n) for n in range(1, 22)})
    output = listing(first, list(range(1, 22)), dates=dates, next_page=True)
    assert any(r.callback == first.callback for r in output)
    assert not service.stop_after_known


def test_repeated_archive_is_incomplete(source, monkeypatch):
    _, service, first = make_spider(source, monkeypatch)
    output = listing(first, [1], next_page=True)
    next_request = next(r for r in output if r.callback == first.callback)
    assert listing(next_request, [1]) == []
    assert service.discovery_failure_count == 1
    assert not service.get_summary()["completed_safely"]


def test_challenge_archive_is_incomplete(source, monkeypatch):
    _, service, first = make_spider(source, monkeypatch)
    response = HtmlResponse(first.url, body=b"<title>Just a moment</title>", request=first)
    assert list(first.callback(response, **first.cb_kwargs)) == []
    assert service.discovery_failure_count == 1
    assert not service.get_summary()["completed_safely"]


def test_detail_identity_mismatch_is_failed_without_overwriting_discovery(source, monkeypatch):
    spider, _, _ = make_spider(source, monkeypatch)
    [record] = list(spider.parse_detail(article(BASE + "/999/redirected"),
        record_key="original", is_known=False, source_record_id="newsinfo.inquirer.net/123"))
    assert record["failed"]
    assert record["error_stage"] == "DETAIL_EXTRACTION"
    assert record["source_record_id"] == "newsinfo.inquirer.net/123"
    assert record["extracted"] is None
    spider.storage.save_detail_html.assert_called_once()
