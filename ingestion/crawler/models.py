from dataclasses import dataclass, field
from typing import Any, Dict, Optional


@dataclass
class CrawlerTask:
    """
    Source-agnostic description of a crawler acquisition run.

    Watchlist usually uses source_config_path.

    Adverse Media can pass an already-loaded
    source_config directly.
    """

    url: str
    source_name: str
    list_name: str

    # Existing Watchlist config path.
    # Optional now because Media can pass source_config directly.
    source_config_path: Optional[str] = None

    # Used by Adverse Media or any caller that already
    # has the crawler/source config loaded.
    source_config: Optional[Dict[str, Any]] = None

    # Existing behavior is preserved.
    fetch_strategy: str = "direct"

    headers: Dict[str, str] = field(
        default_factory=dict
    )

    timeout: int = 30
    retry: int = 3

    download_dir: Optional[str] = None
    source_file_path: Optional[str] = None
    detail_items: Optional[list[dict[str, Any]]] = None
    discovery_items: Optional[list[dict[str, Any]]] = None
    saved_listing_files: dict[str, str] | list[tuple[str, str]] = field(default_factory=dict)
    listing_segment_keys: list[str] = field(default_factory=list)
    # File path -> durable, previously selected articles and discovery counters.
    saved_listing_discovery: dict[str, dict[str, Any]] = field(default_factory=dict)
    spool_scope: str = "default"


@dataclass
class CrawlResult:
    """
    Result of a crawler acquisition run.

    HTML files may be stored on disk, but extracted
    records are returned directly in memory.
    """

    source_file_path: Optional[str]
    records: Any
    record_count: int
    discovered_count: int | None = None
    known_count: int = 0
    new_count: int = 0
    selected_detail_count: int = 0
    missing_detail_count: int = 0
    identity_failure_count: int = 0
    discovery_failure_count: int = 0
    discovery_retry_items: list[dict[str, Any]] = field(default_factory=list)
    reached_source_end: bool | None = None
    stop_reason: str | None = None
    completed_safely: bool | None = None
    discovery_complete: bool | None = None
    missing_details: list[dict[str, Any]] = field(
        default_factory=list
    )
    broken_details: list[dict[str, Any]] = field(
        default_factory=list
    )
    record_spool_path: Optional[str] = None
    record_spool_manifest_path: Optional[str] = None
