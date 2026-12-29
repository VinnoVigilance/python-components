import mimetypes
import json
import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from pathlib import Path
from typing import Any
import os

from infrastructure.database.connection import connection_pool
from infrastructure.storage import seaweedClient
from ingestion.apiCollector.interface import (
    ApiCollectorTask,
    collect,
    collect_profiles,
)
from ingestion.crawler.interface import crawl
from ingestion.crawler.configLoader import load_crawler_config
from ingestion.crawler.models import CrawlerTask
from ingestion.downloader.models import DownloadTask
from ingestion.urlResolver.interface import resolve_url
from ingestion.bypassCollector import BypassCollector
from repositories import jobStateRepository
from repositories import watchlistFileLogRepository
from repositories import watchlistFileRepository
from utils.hashing import calculate_file_hash
from parsing.jsonlParser import JsonlParser


ROOT_DIR = Path(__file__).resolve().parents[2]
WATCHLIST_HOLD_KIND = "watchlist"


@dataclass
class AcquisitionResult:
    source_file_path: Path
    records: list[dict[str, Any]] | None = None
    broken_details: list[dict[str, Any]] = field(default_factory=list)


def acquire_source(
    config: dict[str, Any],
    downloader: Any,
    source_file_path=None,
    *,
    dataset_code: str,
) -> AcquisitionResult:
    """Acquire a source and return a consistent acquisition result."""

    if str(config.get("download_method", "")).upper() == "CRAWLER":
        source_config_path = config.get("source_config")

        if not source_config_path:
            raise ValueError("Crawler source must define 'source_config'.")

        task = CrawlerTask(
            url=config["url"],
            dataset_code=dataset_code,
            source_config_path=source_config_path,
            download_dir=str(ROOT_DIR / "data" / "downloads"),
        )

        crawl_result = crawl(task)

        if not crawl_result.source_file_path:
            raise FileNotFoundError("Crawler did not produce a source HTML file.")

        source_file_path = Path(crawl_result.source_file_path).resolve()

        if not source_file_path.exists():
            raise FileNotFoundError(
                f"Crawler source file was not found: {source_file_path}"
            )

        broken = hold_incomplete_crawl(crawl_result, source_file_path, dataset_code)

        return AcquisitionResult(
            source_file_path=source_file_path,
            records=crawl_result.records,
            broken_details=broken,
        )

    source_file_path = (
        Path(source_file_path).resolve()
        if source_file_path is not None
        else acquire_source_file(
            config=config,
            downloader=downloader,
            dataset_code=dataset_code,
        )
    )

    # A listing can remain unchanged while a linked document is replaced.
    # Opt-in sources finish document acquisition before pipeline deduplication.
    if config.get("document_snapshot"):
        if str(config.get("extraction_method", "")).upper() != "SAVED_HTML_SPIDER":
            raise ValueError("document_snapshot requires SAVED_HTML_SPIDER extraction")
        result = crawl(CrawlerTask(
            url=config["url"], dataset_code=dataset_code,
            source_config_path=str((ROOT_DIR / config["source_config"]).resolve()),
            source_file_path=str(source_file_path),
            download_dir=str(ROOT_DIR / "data" / "downloads"),
        ))
        broken = hold_incomplete_crawl(result, source_file_path, dataset_code)
        records = list(result.records)
        return AcquisitionResult(
            source_file_path=finalize_document_snapshot(source_file_path, records, config),
            records=records, broken_details=broken,
        )

    if config.get("api_config", {}).get("enrich_profiles"):
        if source_file_path.suffix.lower() != ".jsonl":
            result = crawl(CrawlerTask(
                url=config["url"],
                dataset_code=dataset_code,
                source_config_path=str(
                    (ROOT_DIR / config["source_config"]).resolve()
                ),
                source_file_path=str(source_file_path),
                download_dir=str(
                    ROOT_DIR / "data" / "downloads"
                ),
            ))

            records = list(result.records)
            minimum = int(
                config.get("minimum_record_count", 1)
            )

            if len(records) < minimum:
                raise ValueError(
                    f"Only {len(records)} listing records; "
                    f"expected at least {minimum}"
                )

            source_file_path = Path(collect_profiles(
                ApiCollectorTask.from_config(config, dataset_code=dataset_code),
                records,
                source_file_path,
            ))

        records = list(
            JsonlParser().parse(source_file_path, config)
        )

        return AcquisitionResult(
            source_file_path=source_file_path,
            records=records,
        )

    return AcquisitionResult(
        source_file_path=source_file_path
    )


def finalize_document_snapshot(source_file_path: Path, records: list[dict], config: dict) -> Path:
    """Fingerprint complete acquisition without changing the original rendered HTML.

    The separate HTML artifact contains the captured listing plus a non-executable
    manifest of source IDs, document URLs and content hashes. The ordinary file
    hash therefore sees PDF replacements even if their links never change.
    Local paths and timestamps stay out of the manifest. Raw keeps the records
    with their full parsed text; attachment storage still archives the PDF bytes.
    """
    minimum = int(config.get("minimum_record_count", 1))
    if len(records) < minimum:
        raise ValueError(f"Only {len(records)} complete records; minimum expected count is {minimum}")
    manifest = [
        {"source_record_id": record["source_record_id"], "detail": record.get("detail", {}), "documents": sorted(
            [{"url": document["url"], "file_hash": document["file_hash"]}
             for document in record.get("DocumentFiles", [])], key=lambda document: document["url"])}
        for record in sorted(records, key=lambda record: str(record["source_record_id"]))
    ]
    payload = json.dumps(manifest, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
    # Never allow document/source text to close the inert JSON script element.
    payload = payload.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    html = Path(source_file_path).read_text(encoding="utf-8")
    block = '\n<script id="watchlist-document-manifest" type="application/json">' + payload + '</script>\n'
    boundary = html.lower().rfind("</body>")
    if boundary < 0:
        raise ValueError("Document snapshot requires a rendered HTML body")
    path = Path(source_file_path).with_name(Path(source_file_path).stem + ".documents.html")
    temporary = path.with_suffix(".html.tmp")
    temporary.write_text(html[:boundary] + block + html[boundary:], encoding="utf-8")
    temporary.replace(path)
    return path.resolve()


class CrawlOnHold(Exception):
    """A crawl missed detail pages, so its list waits in a holding file."""

    def __init__(self, dataset_code: str, expected_count: int, missing: list[dict]):
        self.dataset_code = dataset_code
        self.expected_count = expected_count
        self.missing = missing
        self.missing_urls = [item["detail_url"] for item in missing]
        super().__init__(
            f"{dataset_code} is waiting: read {expected_count - len(missing)} of "
            f"{expected_count} detail pages. Missing: {', '.join(self.missing_urls[:10])}"
        )


def hold_incomplete_crawl(
    crawl_result: Any,
    source_file_path: Path,
    dataset_code: str,
) -> list[dict]:
    """Hold a crawl that missed pages for temporary reasons; return pages broken on the source."""


    if not crawl_result.missing_details:
        jobStateRepository.delete_state(WATCHLIST_HOLD_KIND, dataset_code)
        return crawl_result.broken_details

    now = datetime.now(timezone.utc).isoformat()
    jobStateRepository.save_state(
        WATCHLIST_HOLD_KIND,
        dataset_code,
        {
            "dataset_code": dataset_code,
            "source_file_path": str(source_file_path),
            "held_at": now,
            "last_tried_at": now,
            "attempts": 1,
            "expected_count": crawl_result.selected_detail_count,
            "records": crawl_result.records,
            "missing": crawl_result.missing_details,
            "broken": crawl_result.broken_details,
        },
    )

    raise CrawlOnHold(
        dataset_code,
        crawl_result.selected_detail_count,
        crawl_result.missing_details,
    )


def retry_held_crawl(config: dict[str, Any], dataset_code: str) -> AcquisitionResult | None:
    """Fetch a held list's missing detail pages; return the full list once complete."""

    held = jobStateRepository.load_state(WATCHLIST_HOLD_KIND, dataset_code)

    if held is None:
        return None

    config_path = (ROOT_DIR / config["source_config"]).resolve()
    # A saved listing can outlive a change from detail fetching to links only.
    if (config.get("extraction_method") == "SAVED_HTML_SPIDER"
            and load_crawler_config(str(config_path)).get("record_mode") == "listing_only"):
        held = {**held, "records": [], "missing": [], "broken": []}

    crawl_result = crawl(
        CrawlerTask(
            url=config["url"],
            dataset_code=dataset_code,
            source_config_path=str(config_path),
            source_file_path=held["source_file_path"],
            download_dir=str(ROOT_DIR / "data" / "downloads"),
            detail_items=held["missing"],
        )
    )

    held.update(
        attempts=held["attempts"] + 1,
        last_tried_at=datetime.now(timezone.utc).isoformat(),
        records=held["records"] + crawl_result.records,
        missing=crawl_result.missing_details,
        broken=held.get("broken", []) + crawl_result.broken_details,
    )

    if crawl_result.missing_details:
        jobStateRepository.save_state(WATCHLIST_HOLD_KIND, dataset_code, held)
        raise CrawlOnHold(dataset_code, held["expected_count"], held["missing"])

    return AcquisitionResult(
        source_file_path=(
            finalize_document_snapshot(Path(held["source_file_path"]), held["records"], config)
            if config.get("document_snapshot") else Path(held["source_file_path"])
        ),
        records=held["records"],
        broken_details=held["broken"],
    )


def release_held_crawl(dataset_code: str) -> None:
    jobStateRepository.delete_state(WATCHLIST_HOLD_KIND, dataset_code)


def calculate_file_metadata(
    file_path: Path,
    original_file_name: str | None = None,
) -> dict[str, Any]:
    source_file_path = Path(file_path).resolve()

    if not source_file_path.exists():
        raise FileNotFoundError(f"Source file not found: {source_file_path}")

    if not source_file_path.is_file():
        raise ValueError(f"Source path is not a file: {source_file_path}")

    file_name = original_file_name or source_file_path.name
    file_type = Path(file_name).suffix.lstrip(".").lower()
    mime_type, _ = mimetypes.guess_type(file_name)

    return {
        "file_name": file_name,
        "file_size": source_file_path.stat().st_size,
        "mime_type": mime_type or "application/octet-stream",
        "file_type": file_type,
        "file_hash": calculate_file_hash(source_file_path),
    }


def acquire_source_file(
    config: dict[str, Any],
    downloader: Any,
    dataset_code: str,
) -> Path:
    """Acquire a normal file/API/manual watchlist source."""

    if config.get("download_method") == "API":
        return _collect_api_source(config=config, dataset_code=dataset_code)

    if config.get("download_method") == "BYPASS":
        return _collect_bypass_source(config=config, dataset_code=dataset_code)

    local_path = config.get("local_path")

    if local_path:
        return _get_manual_file(local_path=local_path)

    source_url = config.get("url")

    if not source_url and not config.get("url_resolver"):
        raise ValueError(
            "The watchlist configuration must contain either 'local_path', 'url', or 'url_resolver'."
        )

    return _download_source_file(
        config=config,
        downloader=downloader,
        dataset_code=dataset_code,
    )


def _get_manual_file(local_path: str) -> Path:
    """Resolve and validate a manually provided source file."""

    source_file_path = Path(local_path)

    if not source_file_path.is_absolute():
        source_file_path = ROOT_DIR / source_file_path

    source_file_path = source_file_path.resolve()

    if not source_file_path.exists():
        raise FileNotFoundError(f"Manual source file not found: {source_file_path}")

    if not source_file_path.is_file():
        raise FileNotFoundError(
            f"Manual source path is not a file: {source_file_path}"
        )

    return source_file_path


def _collect_api_source(config: dict[str, Any], dataset_code: str) -> Path:
    """Acquire an API-based source into a JSONL snapshot."""

    collected_path = collect(ApiCollectorTask.from_config(config, dataset_code=dataset_code))
    source_file_path = Path(collected_path).resolve()

    if not source_file_path.exists():
        raise FileNotFoundError(
            f"Collected API snapshot was not found: {source_file_path}"
        )

    return source_file_path


def _collect_bypass_source(
    config: dict[str, Any],
    dataset_code: str,
) -> Path:
    """
    Acquire a bot-protected source by driving a stealth browser.

    The BypassCollector navigates the page, clears any anti-bot challenge
    (e.g. Cloudflare), runs the configured actions, and saves the rendered
    HTML artifact. It reads its ``bypass_config`` block off the config dict.
    """

    collected_path = BypassCollector().collect(config, dataset_code=dataset_code)

    if collected_path is None:
        raise RuntimeError(
            f"Bypass collection failed for "
            f"{dataset_code}."
        )

    source_file_path = Path(collected_path).resolve()

    if not source_file_path.exists():
        raise FileNotFoundError(
            f"Collected bypass artifact was not found: "
            f"{source_file_path}"
        )

    return source_file_path


def _download_source_file(
    config: dict[str, Any],
    downloader: Any,
    dataset_code: str,
) -> Path:
    download_url = resolve_url(config)

    params = dict(config.get("download_params") or {})
    date_param = config.get("download_date_param")
    if date_param:
        local_time = datetime.now(ZoneInfo(date_param["timezone"]))
        extract_date = local_time.date()
        if local_time.hour < date_param["publication_hour"]:
            extract_date -= timedelta(days=1)
        params[date_param["name"]] = extract_date.strftime(date_param["format"])

    for name, env_name in (
        config.get("download_params_env") or {}
    ).items():
        value = os.getenv(env_name)

        if value is None or not value.strip():
            raise ValueError(
                "Required environment variable is missing: "
                f"{env_name}"
            )

        params[name] = value

    download_task = DownloadTask(
        url=download_url,
        dataset_code=dataset_code,
        file_type=(
            config.get("download_file_type")
            or config.get("file_type")
        ),
        params=params,
        headers=config.get("download_headers") or {},
        filename=config.get("download_filename"),
        timeout=config.get("download_timeout", 30),
        retry=config.get("download_retry", 3),
    )

    downloaded_file_path = downloader.download(download_task)
    source_file_path = Path(downloaded_file_path).resolve()

    if not source_file_path.is_file():
        raise FileNotFoundError(
            "Downloaded source file was not found: "
            f"{source_file_path}"
        )

    if config.get("require_pdf_header"):
        with source_file_path.open("rb") as source_file:
            is_pdf = source_file.read(5) == b"%PDF-"
        if not is_pdf:
            source_file_path.unlink()
            raise ValueError(f"Downloaded response is not a PDF: {download_url}")

    return source_file_path

def store_source_file(
    file_path: str | Path,
    dataset_code: str,
) -> str:
    source_file_path = Path(file_path)
    stored_at = datetime.now()

    object_path = (
        f"{dataset_code}/"
        f"year={stored_at:%Y}/month={stored_at:%m}/day={stored_at:%d}/"
        f"{source_file_path.name}"
    )

    return seaweedClient.upload_file(
        file_path=source_file_path,
        object_path=object_path,
    )


def resolve_lookup_values(dataset_code: str) -> dict[str, int]:
    connection = connection_pool.getconn()

    try:
        with connection:
            with connection.cursor() as cursor:
                return watchlistFileRepository.find_list_type_by_code(
                    cursor=cursor,
                    dataset_code=dataset_code,
                )
    finally:
        connection_pool.putconn(connection)


def check_duplicate(
    source_id: int,
    list_type_id: int,
    file_hash: str,
) -> dict[str, Any]:
    connection = connection_pool.getconn()

    try:
        with connection:
            with connection.cursor() as cursor:
                existing_file = watchlistFileRepository.find_latest_file(
                    cursor=cursor,
                    source_id=source_id,
                    list_type_id=list_type_id,
                )
    finally:
        connection_pool.putconn(connection)

    if existing_file is None:
        return {"duplicate_status": "FIRST_DOWNLOAD"}

    if existing_file["file_hash"] != file_hash:
        return {"duplicate_status": "NEW_VERSION"}

    result = {
        "watchlist_file_id": existing_file["id"],
        "file_version": existing_file["file_version"],
        "storage_path": existing_file["storage_path"],
        "file_status": existing_file["status"],
    }

    if existing_file["normalization_completed"]:
        result["duplicate_status"] = "DUPLICATE_COMPLETED"

    elif existing_file["has_raw_payloads"]:
        result["duplicate_status"] = "RESUME_NORMALIZATION"

    else:
        result["duplicate_status"] = "RESUME_PROCESSING"

    return result


def determine_file_version(
    config: dict[str, Any],
    duplicate_status: str,
    source_id: int,
    list_type_id: int,
) -> str | None:
    if duplicate_status not in {"FIRST_DOWNLOAD", "NEW_VERSION"}:
        raise ValueError(f"Cannot determine a new file version for status: {duplicate_status}")

    versioning_strategy = config["versioning_strategy"]

    if versioning_strategy == "independent":
        return None

    if duplicate_status == "FIRST_DOWNLOAD":
        return "1"

    connection = connection_pool.getconn()

    try:
        with connection:
            with connection.cursor() as cursor:
                latest_version = watchlistFileRepository.find_latest_file_version(
                    cursor=cursor,
                    source_id=source_id,
                    list_type_id=list_type_id,
                )
    finally:
        connection_pool.putconn(connection)

    if latest_version is None:
        raise ValueError("Latest file version was not found.")

    try:
        return str(int(latest_version) + 1)

    except ValueError as error:
        raise ValueError(
            f"Invalid latest file version: {latest_version}"
        ) from error


def insert_watchlist_file(
    config: dict[str, Any],
    file_metadata: dict[str, Any],
    source_id: int,
    list_type_id: int,
    storage_path: str,
    file_version: str | None,
) -> int:
    file_data = {
        "source_id": source_id,
        "list_type_id": list_type_id,
        "list_url": config.get("url"),
        "storage_path": storage_path,
        "file_name": file_metadata["file_name"],
        "file_type": file_metadata["file_type"],
        "mime_type": file_metadata["mime_type"],
        "file_size": file_metadata["file_size"],
        "file_hash": file_metadata["file_hash"],
        "file_version": file_version,
        "download_method": config["download_method"],
    }

    connection = connection_pool.getconn()

    try:
        with connection:
            with connection.cursor() as cursor:
                watchlist_file_id = watchlistFileRepository.insert_watchlist_file(
                    cursor=cursor,
                    file_data=file_data,
                )

                watchlistFileLogRepository.insert_file_log(
                    cursor=cursor,
                    file_id=watchlist_file_id,
                    step="DOWNLOAD",
                    status="SUCCESS",
                    message="Source file downloaded and registered successfully.",
                )

        return watchlist_file_id

    finally:
        connection_pool.putconn(connection)


def mark_watchlist_file_as_failed(
    watchlist_file_id: int,
    step: str,
    error: Exception,
    duration_ms: int | None = None,
) -> None:
    connection = connection_pool.getconn()

    try:
        with connection:
            with connection.cursor() as cursor:
                watchlistFileRepository.mark_file_as_failed(
                    cursor=cursor,
                    watchlist_file_id=watchlist_file_id,
                )

                watchlistFileLogRepository.insert_file_log(
                    cursor=cursor,
                    file_id=watchlist_file_id,
                    step=step,
                    status="FAILED",
                    message=f"{step} step failed.",
                    error_code=type(error).__name__,
                    error_details=str(error),
                    duration_ms=duration_ms,
                )

    finally:
        connection_pool.putconn(connection)


def insert_file_log(
    file_id: int,
    step: str,
    status: str,
    message: str | None = None,
    error_code: str | None = None,
    error_details: str | None = None,
    duration_ms: int | None = None,
) -> int:
    connection = connection_pool.getconn()

    try:
        with connection:
            with connection.cursor() as cursor:
                return watchlistFileLogRepository.insert_file_log(
                    cursor=cursor,
                    file_id=file_id,
                    step=step,
                    status=status,
                    message=message,
                    error_code=error_code,
                    error_details=error_details,
                    duration_ms=duration_ms,
                )

    finally:
        connection_pool.putconn(connection)

