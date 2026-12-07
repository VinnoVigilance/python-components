import asyncio
import math

from scrapy.downloadermiddlewares.retry import RetryMiddleware
from scrapy.utils.response import response_status_message


class MediaRetryMiddleware(RetryMiddleware):
    """
    Retry middleware for Adverse Media.

    Behaviour for temporary source errors:

        first 521/522/524
            -> pause entire crawler for 60 seconds

        second retry failure
            -> pause entire crawler for 600 seconds

        third retry failure
            -> pause entire crawler for 1800 seconds

    Sources may override MEDIA_RETRY_BACKOFF_STATUSES and
    MEDIA_RETRY_BACKOFF_DELAYS, and opt retryable transport exceptions into
    the same pause with MEDIA_RETRY_BACKOFF_EXCEPTIONS. Defaults are unchanged.
    This middleware uses configured delays; it does not read Retry-After.
    """

    BACKOFF_STATUSES = {
        521,
        522,
        524,
    }

    RETRY_DELAYS = {
        1: 60,      # 1 minute
        2: 600,     # 10 minutes
        3: 1800,    # 30 minutes
    }

    def __init__(self, settings):
        super().__init__(settings)

        self.crawler = None
        self._pause_lock = asyncio.Lock()
        self.backoff_statuses = {
            int(status) for status in settings.getlist(
                "MEDIA_RETRY_BACKOFF_STATUSES", sorted(self.BACKOFF_STATUSES),
            )
        }
        self.backoff_delays = [
            float(delay) for delay in settings.getlist(
                "MEDIA_RETRY_BACKOFF_DELAYS", list(self.RETRY_DELAYS.values()),
            )
        ]
        if (any(status < 100 or status > 599 for status in self.backoff_statuses)
                or not self.backoff_delays
                or any(not math.isfinite(delay) or delay <= 0 for delay in self.backoff_delays)):
            raise ValueError("Media retry backoff requires valid HTTP statuses and positive finite delays")
        self.backoff_exceptions = settings.getbool("MEDIA_RETRY_BACKOFF_EXCEPTIONS", False)

    @classmethod
    def from_crawler(cls, crawler):
        middleware = cls(crawler.settings)
        middleware.crawler = crawler
        return middleware

    async def process_response(
        self,
        request,
        response,
    ):
        """
        Handle retryable HTTP responses.
        """

        if request.meta.get(
            "dont_retry",
            False,
        ):
            return response

        if (
            response.status
            not in self.retry_http_codes
        ):
            return response

        reason = response_status_message(
            response.status
        )

        retry_number = (
            request.meta.get(
                "retry_times",
                0,
            )
            + 1
        )

        # Retry limit already reached
        if (
            retry_number
            > request.meta.get("max_retry_times", self.max_retry_times)
        ):
            return response

        # =================================================
        # Normal Scrapy retry
        # =================================================

        if (
            response.status
            not in self.backoff_statuses
        ):
            retry_request = self._retry(
                request,
                reason,
            )

            if retry_request is not None:
                return retry_request

            return response

        # =================================================
        # Source-wide pause
        # =================================================

        await self._pause(request, reason, retry_number)

        retry_request = self._retry(request, reason)
        return retry_request if retry_request is not None else response

    async def process_exception(self, request, exception):
        # Let Scrapy decide whether the exception is retryable and enforce its
        # existing retry budget. IgnoreRequest/circuit-open is not retried.
        retry_request = super().process_exception(request, exception)
        if retry_request is not None and self.backoff_exceptions:
            await self._pause(request, type(exception).__name__, retry_request.meta["retry_times"])
        return retry_request

    async def _pause(self, request, reason, retry_number):
        delay = self.backoff_delays[min(retry_number, len(self.backoff_delays)) - 1]

        async with self._pause_lock:
            spider = (
                self.crawler.spider
                if self.crawler
                else None
            )

            if spider is not None:
                spider.logger.warning(
                    "Temporary source error %s. "
                    "Pausing entire Media crawler "
                    "for %s seconds. "
                    "retry=%s/%s "
                    "url=%s",
                    reason,
                    delay,
                    retry_number,
                    request.meta.get("max_retry_times", self.max_retry_times),
                    request.url,
                )

            engine = self.crawler.engine if self.crawler is not None else None
            was_paused = engine.paused if engine is not None else False
            if engine is not None and not was_paused:
                engine.pause()

            try:
                await asyncio.sleep(delay)

            finally:
                if engine is not None and not was_paused:
                    engine.unpause()

                if spider is not None:
                    spider.logger.info(
                        "Media crawler resumed "
                        "after %s seconds.",
                        delay,
                    )
