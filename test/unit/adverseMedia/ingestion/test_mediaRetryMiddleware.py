"""Bounded retries and source-wide cooldowns, without real waits or network."""

import asyncio
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from scrapy import Request, Spider
from scrapy.exceptions import IgnoreRequest
from scrapy.http import Response
from scrapy.settings import Settings
from twisted.internet.error import ConnectionLost

from ingestion.crawler.middlewares.mediaRetryMiddleware import MediaRetryMiddleware

pytestmark = pytest.mark.unit


def middleware(monkeypatch, *, configured=True, paused=False, cancel=False):
    values = {"RETRY_TIMES": 2, "RETRY_HTTP_CODES": [403, 429, 500, 521]}
    if configured:
        values.update(MEDIA_RETRY_BACKOFF_STATUSES=[403, 429],
                      MEDIA_RETRY_BACKOFF_DELAYS=[60, 600, 1800],
                      MEDIA_RETRY_BACKOFF_EXCEPTIONS=True)
    engine = SimpleNamespace(paused=paused, pause=MagicMock(), unpause=MagicMock())
    crawler = SimpleNamespace(settings=Settings(values), engine=engine, stats=MagicMock(), spider=Spider("test"))
    crawler.spider.crawler = crawler
    instance = MediaRetryMiddleware.from_crawler(crawler)
    waits = []

    async def sleep(delay):
        waits.append(delay)
        if cancel:
            raise asyncio.CancelledError()

    monkeypatch.setattr("ingestion.crawler.middlewares.mediaRetryMiddleware.asyncio.sleep", sleep)
    return instance, engine, waits


@pytest.mark.parametrize("status", [403, 429])
def test_configured_cooldown_and_retry_budget(monkeypatch, status):
    instance, engine, waits = middleware(monkeypatch)

    async def run():
        request = Request("https://example.test/news")
        for count in (1, 2):
            request = await instance.process_response(request, Response(request.url, status=status))
            assert request.meta["retry_times"] == count
        response = Response(request.url, status=status)
        assert await instance.process_response(request, response) is response

    asyncio.run(run())
    assert waits == [60, 600]
    assert engine.pause.call_count == engine.unpause.call_count == 2


def test_default_statuses_delays_and_exception_behavior_are_unchanged(monkeypatch):
    instance, engine, waits = middleware(monkeypatch, configured=False)
    assert instance.backoff_statuses == {521, 522, 524}
    assert instance.backoff_delays == [60, 600, 1800]

    async def run():
        request = Request("https://example.test/news")
        assert await instance.process_exception(request, ConnectionLost()) is not None
        assert await instance.process_response(request, Response(request.url, status=500)) is not None
        assert waits == []
        await instance.process_response(request, Response(request.url, status=521))

    asyncio.run(run())
    assert waits == [60]


@pytest.mark.parametrize("meta", [{"dont_retry": True}, {"max_retry_times": 0}, {"retry_times": 2}])
def test_no_cooldown_without_retry_budget(monkeypatch, meta):
    instance, engine, waits = middleware(monkeypatch)
    request = Request("https://example.test/news", meta=meta)
    response = Response(request.url, status=429)
    assert asyncio.run(instance.process_response(request, response)) is response
    assert waits == []
    engine.pause.assert_not_called()


def test_retryable_exception_cools_down_but_circuit_error_does_not(monkeypatch):
    instance, _, waits = middleware(monkeypatch)
    request = Request("https://example.test/news")
    assert asyncio.run(instance.process_exception(request, ConnectionLost())).meta["retry_times"] == 1
    assert asyncio.run(instance.process_exception(request, IgnoreRequest())) is None
    assert waits == [60]


@pytest.mark.parametrize("paused,cancel", [(True, False), (False, True)])
def test_cooldown_restores_only_its_own_pause_even_on_cancellation(monkeypatch, paused, cancel):
    instance, engine, waits = middleware(monkeypatch, paused=paused, cancel=cancel)
    operation = instance._pause(Request("https://example.test/news"), "test", 1)
    if cancel:
        with pytest.raises(asyncio.CancelledError):
            asyncio.run(operation)
    else:
        asyncio.run(operation)
    assert engine.pause.call_count == engine.unpause.call_count == (0 if paused else 1)


@pytest.mark.parametrize("setting,value", [
    ("MEDIA_RETRY_BACKOFF_STATUSES", [99]),
    ("MEDIA_RETRY_BACKOFF_DELAYS", []),
    ("MEDIA_RETRY_BACKOFF_DELAYS", [0]),
    ("MEDIA_RETRY_BACKOFF_DELAYS", [float("nan")]),
])
def test_invalid_backoff_settings_fail_early(setting, value):
    with pytest.raises(ValueError):
        MediaRetryMiddleware(Settings({setting: value}))
