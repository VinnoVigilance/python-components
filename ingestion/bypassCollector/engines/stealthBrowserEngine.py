"""
StealthBot browser engine implementation.
"""

import asyncio
import json
import logging
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Optional, Any
import time

from sb_stealth_wrapper import StealthBot

from ingestion.bypassCollector.engines.baseEngine import BaseEngine
from ingestion.bypassCollector.engines.compatibleDriver import (
    CompatibleSeleniumBaseDriver,
)
logger = logging.getLogger(__name__)

CHALLENGE_INDICATORS = (
    "turnstile", "just a moment", "verify you are human",
    "incapsula incident id", "request unsuccessful",
)

def _reset_closed_event_loop() -> None:
    """Replace an event loop closed by SeleniumBase CDP mode so Scrapy can run next."""
    try:
        if not asyncio.get_event_loop_policy().get_event_loop().is_closed():
            return
    except RuntimeError:
        pass
    asyncio.set_event_loop(asyncio.new_event_loop())


class StealthBrowserEngine(BaseEngine):
    """
    StealthBot-based browser engine.
    
    Wraps the proven StealthBot implementation for
    Cloudflare bypass.
    """
    
    def __init__(
        self,
        headless: bool = False,
        successCriteria: Optional[list] = None,
        timeoutSeconds: int = 90,
        driverVersion: str = "mlatest",
        binaryLocation: Optional[str] = None,
        navigationMode: str = "safe_get",
        downloadPdfs: bool = False,
        bodyWaitSeconds: Optional[int] = None,

    ):
        """
        Initialize StealthBrowserEngine.

        Args:
            headless: Run browser in headless mode
            successCriteria: Text indicating successful page load
            timeoutSeconds: Default timeout for operations
            driverVersion: chromedriver selector; "mlatest" matches the device's
                Chrome. Override to pin an exact build or "keep" for offline.
            binaryLocation: explicit Chrome binary path; None = auto-detect.
        """
        self.headless = headless
        self.successCriteria = successCriteria or []
        self.timeoutSeconds = timeoutSeconds
        self.driverVersion = driverVersion
        self.binaryLocation = binaryLocation
        self._bot = None
        self.sb = None
        self.navigationMode = navigationMode
        self.downloadPdfs = downloadPdfs
        self.bodyWaitSeconds = bodyWaitSeconds
        self.downloadDirectory = None
        self._downloadTemp = None
        self.last_navigation_error = None
    
    def __enter__(self):
        """Initialize StealthBot."""
        logger.info("Initializing StealthBot...")
        
        try:
            # Handle success criteria - convert list to string if needed
            success_criteria = self.successCriteria
            
            if isinstance(success_criteria, list):
                if success_criteria:
                    success_criteria = success_criteria[0]  # Take first item
                else:
                    success_criteria = ""  # Empty string
            elif not success_criteria:
                success_criteria = ""  # None or empty
            
            self._bot = StealthBot(
                headless=self.headless,
                success_criteria=success_criteria,
                driver_strategy=CompatibleSeleniumBaseDriver(
                    driver_version=self.driverVersion,
                    binary_location=self.binaryLocation,
                    external_pdf=self.downloadPdfs,
                ),
            )
            if self.bodyWaitSeconds is not None:
                self._bot.DEFAULT_TIMEOUT = self.bodyWaitSeconds
            self._bot.CHALLENGE_INDICATORS = CHALLENGE_INDICATORS

            self._bot.__enter__()
            self.sb = self._bot.sb

            if self.navigationMode == "uc_open":
                try:
                    self.sb.activate_cdp_mode()
                except Exception as e:
                    logger.warning(f"CDP mode activation failed: {e}")
            if self.downloadPdfs:
                self._downloadTemp = TemporaryDirectory(prefix="watchlist_pdf_")
                self.downloadDirectory = Path(self._downloadTemp.name)
                if self.navigationMode == "safe_get":
                    self.sb.activate_cdp_mode(
                        "about:blank", downloads_path=str(self.downloadDirectory)
                    )
                else:
                    self.sb.driver.execute_cdp_cmd("Browser.setDownloadBehavior", {
                        "behavior": "allow",
                        "downloadPath": str(self.downloadDirectory),
                    })
            
            logger.info("StealthBot initialized successfully")
            return self
        except Exception as e:
            logger.error(f"Failed to initialize StealthBot: {type(e).__name__}: {e}")
            if self.sb is not None:
                self.__exit__(type(e), e, e.__traceback__)
            raise
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Clean up StealthBot."""
        if self._bot:
            try:
                self._bot.__exit__(exc_type, exc_val, exc_tb)
                logger.info("StealthBot closed successfully")
            except Exception as e:
                logger.error(f"Error closing StealthBot: {type(e).__name__}: {e}")
        if self._downloadTemp is not None:
            try:
                self._downloadTemp.cleanup()
            except OSError as error:
                logger.warning("Could not remove browser download directory: %s", error)
            self._downloadTemp = None
            self.downloadDirectory = None
        _reset_closed_event_loop()

    def navigate(self, url: str, settle_seconds: float = 5) -> bool:
        """
        Navigate to URL using safe_get, then pause settle_seconds for the page to initialize.

        Args:
            url: Destination URL
            settle_seconds: Fixed pause after loading; 0 when the caller waits for an element

        Returns:
            True if navigation succeeded
        """
        logger.info(f"Navigating to: {url}")
        self.last_navigation_error = None

        try:
            if self.navigationMode == "uc_open":
                self.sb.driver.set_page_load_timeout(
                    self.timeoutSeconds
                )
                self.sb.driver.uc_open(url)

            elif self.navigationMode == "safe_get":
                self._bot.safe_get(url)

            else:
                raise ValueError(
                    f"Unsupported navigation mode: "
                    f"{self.navigationMode}"
                )
            logger.info("Navigation completed successfully")
            try:
                self.sb.solve_captcha()
            except Exception as e:
                logger.debug(f"solve_captcha skipped: {type(e).__name__}: {e}")

            if settle_seconds > 0:
                time.sleep(settle_seconds)

            return True
        except Exception as e:
            if self.downloadDirectory is not None and any(self.downloadDirectory.iterdir()):
                logger.info("Browser download started during navigation: %s", type(e).__name__)
                return True
            logger.error(f"Navigation failed: {type(e).__name__}: {e}")
            self.last_navigation_error = {
                "type": type(e).__name__,
                "message": str(e),
            }
            return False
    
    def getHtml(self) -> Optional[str]:
        """
        Get current DOM HTML.
        
        Returns:
            Full rendered HTML string or None
        """
        logger.info("Retrieving DOM HTML...")
        
        try:
            html = self.sb.execute_script(
                "return document.documentElement.outerHTML;"
            )
            
            if html:
                logger.info(f"Retrieved {len(html):,} characters")
                return html
            else:
                logger.info("Retrieved empty HTML")
                return None
        except Exception as e:
            logger.error(f"Failed to retrieve HTML: {type(e).__name__}: {e}")
            return None

    def fetchText(self, url: str) -> Optional[str]:
        """
        Fetch a URL's raw body from inside the cleared browser session.

        Runs a same-origin XHR in the page, so the Cloudflare clearance
        cookies set during navigate() are sent automatically. This is the
        "bypass then API" step: the challenge is already cleared, so we pull
        the JSON straight from the endpoint instead of reading the <pre> the
        browser wraps around a rendered .json page.
        """
        logger.info(f"Fetching body via browser session: {url}")

        try:
            # UC/CDP mode evaluates the script as an expression, so a top-level
            # `return` is illegal and script arguments are not passed. Wrap the
            # synchronous XHR in an IIFE (an expression) with the URL embedded.
            script = (
                "(function(u){"
                "var xhr = new XMLHttpRequest();"
                "xhr.open('GET', u, false);"
                "xhr.send(null);"
                "return xhr.responseText;"
                "})(" + json.dumps(url) + ")"
            )
            text = self.sb.execute_script(script)

            if text:
                logger.info(f"Fetched {len(text):,} characters")
                return text

            logger.error("Fetched empty response")
            return None
        except Exception as e:
            logger.error(f"Failed to fetch body: {type(e).__name__}: {e}")
            return None

    def getSessionHeaders(self) -> dict:
        """Return the cleared session's User-Agent and cookies as HTTP headers."""
        userAgent = self.evaluateAwait("Promise.resolve(navigator.userAgent)")
        cookies = self.sb.get_cookies() or []

        return {
            "User-Agent": userAgent,
            "Cookie": "; ".join(
                f"{cookie['name']}={cookie['value']}" for cookie in cookies
            ),
        }

    def getPageTitle(self) -> Optional[str]:
        """Get current page title."""
        try:
            return self.sb.get_page_title()
        except Exception as e:
            logger.error(f"Failed to get page title: {type(e).__name__}: {e}")
            return None
    
    def getCurrentUrl(self) -> Optional[str]:
        """Get current URL."""
        try:
            return self.sb.get_current_url()
        except Exception as e:
            logger.error(f"Failed to get current URL: {type(e).__name__}: {e}")
            return None
    
    def isElementPresent(self, selector: str) -> bool:
        """
        Check if element exists.
        
        Args:
            selector: CSS selector
            
        Returns:
            True if element is present
        """
        try:
            return self.sb.is_element_present(selector)
        except Exception:
            return False
    
    def waitForElement(
        self,
        selector: str,
        timeout: int = 60
    ) -> bool:
        """
        Wait for element to appear.
        
        Args:
            selector: CSS selector to wait for
            timeout: Maximum seconds to wait
            
        Returns:
            True if element appeared
        """
        logger.info(f"Waiting for element: {selector}")
        
        start = time.time()
        next_log = 5

        while time.time() - start < timeout:
            try:
                if self.sb.is_element_present(selector):
                    logger.info(f"Element found: {selector}")
                    return True
            except Exception:
                pass

            time.sleep(0.5)
            elapsed = int(time.time() - start)
            if elapsed >= next_log:
                logger.warning(f"Still waiting... {elapsed}/{timeout}s")
                next_log += 5

        logger.error(f"Element not found after {timeout}s: {selector}")
        return False
    
    def waitForPageLoad(self, timeout: int = 30) -> bool:
        """Wait until the page HTML is parsed and its scripts have run (images may still load)."""
        start = time.time()

        while time.time() - start < timeout:
            try:
                if self.sb.execute_script("return document.readyState;") in ("interactive", "complete"):
                    return True
            except Exception:
                pass

            time.sleep(0.25)

        logger.warning(f"Page still loading after {timeout}s")
        return False

    def waitForText(
        self,
        text: str,
        timeout: int = 60
    ) -> bool:
        """
        Wait for text to appear in page.
        
        Args:
            text: Text to search for
            timeout: Maximum seconds to wait
            
        Returns:
            True if text appeared
        """
        logger.info(f"Waiting for text: {text}")
        
        start = time.time()
        
        while time.time() - start < timeout:
            html = self.getHtml()
            
            if html and text.lower() in html.lower():
                logger.info(f"Text found: {text}")
                return True
            
            time.sleep(2)
            elapsed = int(time.time() - start)
            logger.warning(f"Still waiting... {elapsed}/{timeout}s")
        
        logger.error(f"Text not found after {timeout}s: {text}")
        return False
    
    def saveScreenshot(self, filepath: str) -> bool:
        """
        Save screenshot of current page.
        
        Args:
            filepath: Where to save screenshot
            
        Returns:
            True if saved successfully
        """
        try:
            self.sb.save_screenshot(filepath)
            logger.info(f"Screenshot saved: {filepath}")
            return True
        except Exception as e:
            logger.error(f"Screenshot failed: {type(e).__name__}: {e}")
            return False
    
    def executeScript(self, script: str, *args) -> Any:
        """
        Execute JavaScript.

        Args:
            script: JavaScript code to execute
            *args: Arguments for script

        Returns:
            Script result
        """
        try:
            return self.sb.execute_script(script, *args)
        except Exception as e:
            logger.error(f"Script execution failed: {type(e).__name__}: {e}")
            return None

    def evaluateAwait(self, expression: str) -> Any:
        """Evaluate a Promise-returning JS expression and return its value (CDP
        ``await_promise``); falls back to ``executeScript`` without CDP."""
        if self.navigationMode == "uc_open":
            self.sb.driver.set_script_timeout(
                self.timeoutSeconds
            )

            script = """
                const done = arguments[arguments.length - 1];

                Promise.resolve()
                    .then(() => (
            """ + expression + """
                    ))
                    .then(
                        value => done({
                            ok: true,
                            value: value
                        }),
                        error => done({
                            ok: false,
                            error: String(error)
                        })
                    );
            """

            result = self.sb.driver.execute_async_script(script)

            if not isinstance(result, dict) or not result.get("ok"):
                raise RuntimeError(
                    f"Async JavaScript failed: {result}"
                )

            return result.get("value")
        cdp = getattr(self.sb, "cdp", None)

        if cdp is None:
            return self.executeScript(expression)

        try:
            return cdp.loop.run_until_complete(
                cdp.page.evaluate(expression, await_promise=True)
            )
        except Exception as e:
            logger.error(f"Async evaluate failed: {type(e).__name__}: {e}")
            return None
