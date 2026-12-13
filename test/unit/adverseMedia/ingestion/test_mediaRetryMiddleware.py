"""Default retry budgets and pause ownership without real waits or network."""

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


def middleware(monkeypatch, *, paused=False, cancel=False):
    settings = Settings({"RETRY_TIMES": 2, "RETRY_HTTP_CODES": [403, 429, 500, 521, 522, 524]})
    engine = SimpleNamespace(paused=paused, pause=MagicMock(), unpause=MagicMock())
    crawler = SimpleNamespace(settings=settings, engine=engine, stats=MagicMock(), spider=Spider("test"))
    crawler.spider.crawler = crawler
    instance = MediaRetryMiddleware.from_crawler(crawler)
    waits = []

    async def sleep(delay):
        waits.append(delay)
        if cancel:
            raise asyncio.CancelledError()

    monkeypatch.setattr("ingestion.crawler.middlewares.mediaRetryMiddleware.asyncio.sleep", sleep)
    return instance, engine, waits


@pytest.mark.parametrize("status", [521, 522, 524])
def test_default_cooldown_respects_retry_budget(monkeypatch, status):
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


@pytest.mark.parametrize("status", [403, 429, 500])
def test_other_retryable_statuses_use_normal_retry_without_cooldown(monkeypatch, status):
    instance, engine, waits = middleware(monkeypatch)
    request = Request("https://example.test/news")
    result = asyncio.run(instance.process_response(request, Response(request.url, status=status)))
    assert result.meta["retry_times"] == 1
    assert waits == []
    engine.pause.assert_not_called()
    engine.unpause.assert_not_called()


@pytest.mark.parametrize("meta", [
    {"dont_retry": True}, {"max_retry_times": 0}, {"retry_times": 2},
    {"max_retry_times": 1, "retry_times": 1},
])
def test_no_cooldown_without_retry_budget(monkeypatch, meta):
    instance, engine, waits = middleware(monkeypatch)
    request = Request("https://example.test/news", meta=meta)
    response = Response(request.url, status=521)
    assert asyncio.run(instance.process_response(request, response)) is response
    assert waits == []
    engine.pause.assert_not_called()
    engine.unpause.assert_not_called()


def test_request_can_raise_retry_limit_and_delay_is_capped(monkeypatch):
    instance, engine, waits = middleware(monkeypatch)

    async def run():
        request = Request("https://example.test/news", meta={"max_retry_times": 4})
        for count in range(1, 5):
            request = await instance.process_response(request, Response(request.url, status=521))
            assert request.meta["retry_times"] == count
        response = Response(request.url, status=521)
        assert await instance.process_response(request, response) is response

    asyncio.run(run())
    assert waits == [60, 600, 1800, 1800]
    assert engine.pause.call_count == engine.unpause.call_count == 4


@pytest.mark.parametrize("paused", [False, True])
@pytest.mark.parametrize("cancel", [False, True])
def test_cooldown_restores_only_its_own_pause_even_on_cancellation(monkeypatch, paused, cancel):
    instance, engine, waits = middleware(monkeypatch, paused=paused, cancel=cancel)
    request = Request("https://example.test/news")
    operation = instance.process_response(request, Response(request.url, status=521))
    if cancel:
        with pytest.raises(asyncio.CancelledError):
            asyncio.run(operation)
    else:
        asyncio.run(operation)
    assert waits == [60]
    assert engine.pause.call_count == engine.unpause.call_count == (0 if paused else 1)


def test_transport_exceptions_use_inherited_retry_without_cooldown(monkeypatch):
    instance, engine, waits = middleware(monkeypatch)
    request = Request("https://example.test/news")
    retry = instance.process_exception(request, ConnectionLost())
    assert retry.meta["retry_times"] == 1
    exhausted = request.replace(meta={"retry_times": 2})
    assert instance.process_exception(exhausted, ConnectionLost()) is None
    assert instance.process_exception(request, IgnoreRequest()) is None
    assert waits == []
    engine.pause.assert_not_called()
    engine.unpause.assert_not_called()
