"""
Main BypassCollector orchestrator.
"""

import logging
import shutil
from dataclasses import dataclass
from pathlib import Path
from datetime import datetime
from typing import Callable, Dict, Any, Optional

from ingestion.bypassCollector.engines.stealthBrowserEngine import StealthBrowserEngine
from ingestion.bypassCollector.actionExecutor import ActionExecutor
logger = logging.getLogger(__name__)

DEFAULT_MIN_SIZE_BYTES = 1000


@dataclass(frozen=True)
class BypassCollectionResult:
    """A validated artifact and its optional pagination continuation."""

    file_path: Path
    status: str = "complete"
    page_count: int | None = None
    continuation_url: str | None = None
    error: str | None = None


class BypassCollector:
    """
    Collects raw artifacts from protected sources.
    
    Flow:
    1. Initialize engine (chosen from the declared challenge)
    2. Navigate to URL (the engine clears the challenge itself)
    3. Execute collection actions
    4. Validate artifact
    5. Return saved file path
    
    Usage:
        config = {
            "bypass_config": {
                "challenge": "cloudflare",
                "headless": False,
                "actions": [...]
            }
        }
        
        collector = BypassCollector()
        filepath = collector.collect(config, dataset_code="EXAMPLE_CODE")
    """

    # Which engine clears which challenge. The config declares the
    # challenge (e.g. "cloudflare") and the collector picks the engine that
    # handles it -- the challenge is never detected from the page at runtime.
    CHALLENGE_ENGINES = {
        "cloudflare": "stealth_browser",
        "akamai": "stealth_browser",
        "imperva": "stealth_browser",
        "incapsula": "stealth_browser",
    }

    def __init__(
        self,
        outputDir: Path = Path("data/downloads")
    ):
        """
        Initialize BypassCollector.

        Args:
            outputDir: Base directory for saved artifacts
        """
        self.outputDir = outputDir
        self.actionExecutor = ActionExecutor()
    
    def collect(
        self, config: Dict[str, Any], dataset_code: str
    ) -> Optional[Path]:
        """Return only complete artifacts for existing callers."""
        result = self.collect_result(config, dataset_code=dataset_code)
        return result.file_path if result is not None and result.status == "complete" else None

    def collect_result(
        self, config: Dict[str, Any], *, dataset_code: str, allow_partial: bool = False,
        page_callback: Callable[[str, str], bool] | None = None,
    ) -> Optional[BypassCollectionResult]:
        """Collect an artifact; a Next-link callback returns whether to keep paging.

        The callback receives the validated page URL and HTML, once per page.
        A False result completes the caller's requested discovery boundary.
        It is a runtime dependency, never executable code from configuration.
        """
        
        if not dataset_code:
            raise ValueError("dataset_code is required")

        bypassConfig = config.get("bypass_config", {})
        
        # Build context
        context = {
            "dataset_code": dataset_code,
            "url": config.get("url"),
            "outputDir": self._buildOutputDir(dataset_code),
            "allowPartial": allow_partial,
            "pageCallback": page_callback,
        }
        
        # Initialize engine
        engine = self._createEngine(bypassConfig)
        
        if not engine:
            logger.error("Failed to create engine")
            return None
        
        try:
            with engine:
                # Navigate to URL
                url = config.get("url")
                
                if url:
                    if not engine.navigate(url):
                        return None
                else:
                    logger.error("No URL in config")
                    return None

                # No challenge detection here: the engine chosen for the
                # declared challenge (e.g. the stealth browser for
                # "cloudflare") clears it during navigate().

                # Execute actions
                actions = bypassConfig.get("actions", [])
                
                if not actions:
                    logger.error("No actions defined in bypass_config")
                    return None
                if page_callback is not None and (
                    actions[-1].get("action") != "save_paginated_html"
                    or actions[-1].get("pagination_type", "query") != "next_link"
                ):
                    logger.error("A page callback requires a final Next-link save action")
                    return None
                if (allow_partial or page_callback is not None) and any(
                    action.get("action") == "save_paginated_html"
                    and action.get("pagination_type", "query") == "next_link"
                    for action in actions[:-1]
                ):
                    logger.error("Partial pagination saving must be the final collection action")
                    return None
                
                success = self.actionExecutor.executeActions(
                    actions,
                    context,
                    engine
                )
                
                if not success:
                    logger.error("Actions failed")
                    return None
                
                # Validate the saved artifact before returning it.
                if self._validateArtifact(
                    context,
                    bypassConfig
                ):
                    savedFile = context.get("savedFile")
                    
                    if savedFile:
                        outcome = context.get("paginationOutcome", {})
                        status = outcome.get("status", "complete")
                        if status == "partial" and not allow_partial:
                            return None
                        logger.info("Collection saved with status %s", status)
                        return BypassCollectionResult(
                            file_path=Path(savedFile), status=status,
                            page_count=outcome.get("page_count"),
                            continuation_url=outcome.get("continuation_url"),
                            error=outcome.get("error"),
                        )
                
                return None
        except Exception as e:
            logger.error(f"Collection failed: {type(e).__name__}: {e}")
            return None
        finally:
            # Always tidy up after the browser, even on failure. Runs after
            # the engine has closed (the `with` block above has exited).
            self._cleanupBrowserArtifacts()

    def _cleanupBrowserArtifacts(self) -> None:
        """
        Remove the browser engine's scratch download folder.

        The stealth engine (SeleniumBase underneath) creates a
        ``downloaded_files/`` folder + driver lock files in the working
        directory as a side effect of driving the browser. Our real artifact
        is saved under data/downloads by the save_html action, so this scratch
        folder is never our output and is safe to delete after every run --
        important on a long-lived server where it would otherwise accumulate.
        """
        scratch = Path("downloaded_files")

        if not scratch.exists():
            return

        try:
            shutil.rmtree(scratch)
            logger.info(f"Cleaned up browser scratch folder: {scratch}")
        except Exception as e:
            logger.warning(
                f"Could not remove {scratch}: {type(e).__name__}: {e}"
            )

    def _createEngine(
        self,
        bypassConfig: Dict[str, Any]
    ) -> Optional[Any]:
        """
        Create browser engine based on config.
        
        Args:
            bypassConfig: Engine configuration
            
        Returns:
            Engine instance or None
        """
        
        # The engine is chosen from the declared challenge (e.g.
        # "cloudflare" -> stealth browser). An explicit "engine" key still
        # wins, for a source that ever needs to force a specific engine.
        engineType = bypassConfig.get("engine")

        if not engineType:
            challenge = bypassConfig.get("challenge")
            engineType = self.CHALLENGE_ENGINES.get(challenge)

        if not engineType:
            logger.error(
                "No engine for challenge "
                f"{bypassConfig.get('challenge')!r}; set a known 'challenge' "
                "or an explicit 'engine' in bypass_config."
            )
            return None

        if engineType == "stealth_browser":
            return StealthBrowserEngine(
                headless=bypassConfig.get("headless", False),
                successCriteria=bypassConfig.get(
                    "success_criteria",
                    [],
                ),
                timeoutSeconds=bypassConfig.get(
                    "timeout_seconds",
                    90,
                ),
                navigationMode=bypassConfig.get(
                    "navigation_mode",
                    "safe_get",
                ),
                bodyWaitSeconds=bypassConfig.get("body_wait_seconds"),
                downloadPdfs=any(
                    action.get("action") == "save_pdf"
                    and action.get("download_mode") == "navigation"
                    for action in bypassConfig.get("actions", [])
                ),
            )
        
        elif engineType == "playwright":
            # Future: Playwright engine
            logger.warning("Playwright engine not yet implemented")
            return None
        
        else:
            logger.error(f"Unknown engine: {engineType}")
            return None
    
    def _buildOutputDir(self, dataset_code: str) -> Path:
        """Build the dated output directory under the dataset code."""
        now = datetime.now()
        
        outputDir = (
            self.outputDir
            / dataset_code
            / f"year={now.year}"
            / f"month={now.month:02d}"
            / f"day={now.day:02d}"
        )
        
        outputDir.mkdir(parents=True, exist_ok=True)
        
        return outputDir
    
    def _validateArtifact(
        self,
        context: Dict[str, Any],
        bypassConfig: Dict[str, Any]
    ) -> bool:
        """
        Validate collected artifact.
        
        Args:
            context: Collection context
            bypassConfig: Validation config
            
        Returns:
            True if validation passed
        """
        
        savedFile = context.get("savedFile")
        
        if not savedFile:
            logger.error("No saved file to validate")
            return False

        configured_validation = bypassConfig.get("validation")
        if configured_validation is None:
            if context.get("paginationOutcome", {}).get("status") == "partial":
                return True
            if Path(savedFile).suffix.lower() not in {".html", ".htm"}:
                return True

        validation = {
            "min_size_bytes": DEFAULT_MIN_SIZE_BYTES,
            **(configured_validation or {}),
        }
        
        filepath = Path(savedFile)
        
        if not filepath.exists():
            logger.error(f"File not found: {filepath}")
            return False
        
        # Size validation
        minSize = validation.get("min_size_bytes")
        
        if minSize:
            size = filepath.stat().st_size
            
            if size < minSize:
                logger.info(
                    f"File too small: {size} bytes "
                    f"(minimum: {minSize})"
                )
                return False
        
        # Content validation
        requiredContent = validation.get("required_content", [])
        if context.get("paginationOutcome", {}).get("status") == "partial":
            requiredContent = validation.get("partial_required_content", requiredContent)
        
        if requiredContent:
            try:
                with open(filepath, "r", encoding="utf-8") as f:
                    html = f.read()
                
                htmlLower = html.lower()
                
                for content in requiredContent:
                    if content.lower() not in htmlLower:
                        logger.info(
                            f"Missing content: {content}"
                        )
                        return False
            except Exception as e:
                logger.error(f"Could not read file: {type(e).__name__}: {e}")
                return False
        
        logger.info("Validation passed")
        return True
