"""To-do list of Media items that failed and must be retried by later runs."""

from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Any

from repositories import jobStateRepository


MEDIA_TODO_KIND = "media"
_pending_kind = MEDIA_TODO_KIND
_INITIAL_KIND = "media_initial"
ACQUISITION_KEY = "acquisition:source"
_DONE_STATUSES = {"INSERTED", "SKIPPED"}


@contextmanager
def pending_scope(kind: str):
    """Select pending storage for one isolated Media worker and its threads."""
    global _pending_kind
    previous = _pending_kind
    _pending_kind = kind
    try:
        yield
    finally:
        _pending_kind = previous


def pending_kind() -> str:
    return _pending_kind


def start_initial_run(run_id: str, dataset_codes: list[str]) -> str:
    """Register a fresh INITIAL queue so interrupted runs remain recoverable."""
    jobStateRepository.save_state(_INITIAL_KIND, run_id, {"datasets": dataset_codes})
    return f"{_INITIAL_KIND}/{run_id}"


def merge_initial_run(run_id: str, dataset_codes: list[str]) -> None:
    """Transfer selected unfinished items before removing their run-local state."""
    kind = f"{_INITIAL_KIND}/{run_id}"
    for dataset_code in dataset_codes:
        initial = jobStateRepository.load_state(kind, dataset_code)
        if initial is None:
            continue
        persistent = jobStateRepository.load_state(MEDIA_TODO_KIND, dataset_code) or {
            "dataset_code": dataset_code, "items": {},
        }
        for key, item in initial.get("items", {}).items():
            persistent["items"][key] = {**persistent["items"].get(key, {}), **item}
        if persistent["items"]:
            jobStateRepository.save_state(MEDIA_TODO_KIND, dataset_code, persistent)
        jobStateRepository.delete_state(kind, dataset_code)
    if not jobStateRepository.list_state_names(kind):
        jobStateRepository.delete_state(_INITIAL_KIND, run_id)


def recover_initial_runs(dataset_codes: list[str]) -> None:
    """Merge interrupted INITIAL queues only for the selected datasets."""
    for run_id in jobStateRepository.list_state_names(_INITIAL_KIND):
        manifest = jobStateRepository.load_state(_INITIAL_KIND, run_id) or {}
        selected = [name for name in dataset_codes if name in manifest.get("datasets", [])]
        merge_initial_run(run_id, selected)


def load_items(dataset_code: str) -> list[dict[str, Any]]:
    state = jobStateRepository.load_state(_pending_kind, dataset_code)
    return list((state or {}).get("items", {}).values())


def queue_items(
    dataset_code: str, pending: list[dict[str, Any]],
    completed_keys: list[str] | None = None,
) -> None:
    """Save pending acquisition or processing work without changing other items."""
    state = jobStateRepository.load_state(_pending_kind, dataset_code) or {
        "dataset_code": dataset_code, "items": {},
    }
    for key in completed_keys or []:
        state["items"].pop(key, None)
    for item in pending:
        key = item["record_key"]
        state["items"][key] = {**state["items"].get(key, {}), **item}
    jobStateRepository.save_state(_pending_kind, dataset_code, state)


def remove_items(dataset_code: str, keys: list[str]) -> None:
    """Complete acquisition work after its downloaded children are durable."""
    state = jobStateRepository.load_state(_pending_kind, dataset_code)
    if state:
        for key in keys:
            state["items"].pop(key, None)
        if state["items"]:
            jobStateRepository.save_state(_pending_kind, dataset_code, state)
        else:
            jobStateRepository.delete_state(_pending_kind, dataset_code)


def _candidate_keys(
    acquired: dict[str, Any],
    result: dict[str, Any],
) -> list[str]:
    extracted = acquired.get("extracted") or {}
    keys = (
        result.get("record_key"),
        acquired.get("record_key"),
        acquired.get("detail_url"),
        extracted.get("SourceURL"),
        acquired.get("detail_file_path"),
        acquired.get("discovery_retry_key"),
    )
    return [str(key) for key in keys if key]


def _retry_item(
    acquired: dict[str, Any],
    document_errors: list[dict[str, Any]] | None = None,
    refetch_on_document_error: bool = False,
) -> dict[str, Any] | None:
    """Keep what a later run needs to retry one failed item."""

    if acquired.get("retry_listing"):
        return {"kind": "list_only", "record_key": acquired["record_key"]}

    if acquired.get("discovery_retry_item"):
        return dict(acquired["discovery_retry_item"])

    extracted = acquired.get("extracted") or {}
    detail_url = acquired.get("detail_url") or extracted.get("SourceURL")
    errors = document_errors if document_errors is not None else extracted.get("DocumentErrors", [])
    # Refetch when configured or when acquisition failed. Otherwise parse-only
    # failures reuse the saved manifest. Unstaged errors are acquisition errors.
    if (detail_url and acquired.get("record_key")
            and ((refetch_on_document_error and errors) or acquired.get("error_stage") == "DOCUMENT_FETCH"
                 or any(error.get("stage") != "parse" for error in errors))):
        return {
            "kind": "fetch",
            "record_key": acquired["record_key"],
            "detail_url": detail_url,
            "source_record_id": acquired.get("source_record_id") or extracted.get("SourceRecordId"),
            "identity_fields": acquired.get("identity_fields") or {},
        }

    if refetch_on_document_error and errors:
        # A URL is required: do not silently fall back to a local file.
        return None

    detail_file_path = acquired.get("detail_file_path")

    if detail_file_path and (Path(detail_file_path).is_file() or acquired.get("discovery_context")):
        return {
            "kind": "process",
            "record_key": acquired.get("record_key"),
            "detail_file_path": detail_file_path,
            "extracted": acquired.get("extracted"),
            "source_record_id": acquired.get("source_record_id"),
            "identity_fields": acquired.get("identity_fields") or {},
            **({"discovery_context": acquired["discovery_context"]} if acquired.get("discovery_context") else {}),
        }

    if detail_url and acquired.get("record_key"):
        return {
            "kind": "fetch",
            "record_key": acquired["record_key"],
            "detail_url": detail_url,
            "source_record_id": acquired.get("source_record_id"),
            "identity_fields": acquired.get("identity_fields") or {},
        }

    return None


def update_items(
    dataset_code: str,
    acquired_records: list[dict[str, Any]],
    record_results: list[dict[str, Any]],
    discovery_retry_items: list[dict[str, Any]] | None = None,
    acquisition_complete: bool | None = None,
    refetch_on_document_error: bool = False,
) -> dict[str, int]:
    """Remove items that reached Core; add or update items that failed."""

    state = jobStateRepository.load_state(_pending_kind, dataset_code) or {
        "dataset_code": dataset_code,
        "items": {},
    }
    items = state["items"]
    if acquisition_complete:
        items.pop(ACQUISITION_KEY, None)
    now = datetime.now(timezone.utc).isoformat()
    added = 0
    removed = 0
    unretryable = 0
    completed_segments = []
    acquired_keys = {record.get("record_key") for record in acquired_records}

    for discovery in discovery_retry_items or []:
        # Use the article URL when present, otherwise retain the full entry and
        # surrounding context for manual review without relying on position.
        entry = discovery.get("entry")
        identity = discovery.get("entry_url")
        identity = identity or [entry, discovery.get("previous_entry"), discovery.get("next_entry")]
        fingerprint = json.dumps([discovery["index_file_url"], identity], sort_keys=True, ensure_ascii=False)
        key = "discovery:" + hashlib.sha256(fingerprint.encode("utf-8")).hexdigest()
        previous = items.get(key, {})
        items[key] = {**discovery, "record_key": key,
                      "attempts": previous.get("attempts", 0) + 1,
                      "first_failed_at": previous.get("first_failed_at", now),
                      "last_failed_at": now, "error_stage": "DISCOVERY"}
        added += not bool(previous)

    for acquired, result in zip(acquired_records, record_results):
        keys = _candidate_keys(acquired, result)
        if acquired.get("listing_segment_complete"):
            if (result.get("status") in _DONE_STATUSES
                    and set(acquired.get("expected_detail_keys", [])) <= acquired_keys):
                completed_segments.extend(acquired["listing_segment_complete"])
            continue

        document_errors = result.get("document_errors")
        if document_errors is None:
            document_errors = (acquired.get("extracted") or {}).get("DocumentErrors")
        if result.get("status") in _DONE_STATUSES and not document_errors:
            for key in keys:
                if items.pop(key, None) is not None:
                    removed += 1
            continue

        previous = next(
            (items.pop(key) for key in keys if key in items),
            {},
        )
        item = _retry_item(acquired, document_errors, refetch_on_document_error) or (dict(previous) if previous else None)

        if item is None or not keys:
            unretryable += 1
            continue
        item.update(
            attempts=previous.get("attempts", 0) + 1,
            first_failed_at=previous.get("first_failed_at", now),
            last_failed_at=now,
            error=document_errors or result.get("error"),
            error_stage="DOCUMENTS" if document_errors else result.get("error_stage"),
        )
        items[keys[0]] = item
        added += 0 if previous else 1

    if not unretryable and len(acquired_records) == len(record_results):
        for key in completed_segments:
            removed += items.pop(key, None) is not None

    if items:
        jobStateRepository.save_state(_pending_kind, dataset_code, state)
    else:
        jobStateRepository.delete_state(_pending_kind, dataset_code)

    return {
        "todo_added_count": added,
        "todo_removed_count": removed,
        "todo_unretryable_count": unretryable,
        "todo_pending_count": len(items),
    }
