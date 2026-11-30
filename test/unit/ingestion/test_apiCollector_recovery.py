from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock

import pytest
import requests

from ingestion.apiCollector import collector
from ingestion.apiCollector.models import ApiCollectionResult, ApiCollectorTask

pytestmark = pytest.mark.unit


def task_for(tmp_path, pagination=None):
    return ApiCollectorTask(
        url="https://example.test/api", source_name="SRC", list_name="DATA",
        pagination=pagination or {"type": "page", "page_param": "page", "start_page": 1},
        write_mode="record_files", record_id_path="id", download_dir=str(tmp_path),
    )


@pytest.mark.parametrize("pagination,param,positions", [
    ({"type": "page", "page_param": "page", "start_page": 1}, "page", [1, 2, 3, 4]),
    ({"type": "offset", "offset_param": "start", "page_size": 10, "start_page": 0}, "start", [0, 10, 20, 30]),
])
def test_failed_page_keeps_successful_files_and_continues(tmp_path, monkeypatch, pagination, param, positions):
    task = task_for(tmp_path, pagination)
    seen = []
    def fetch(task, query, transport):
        position = query[param]
        seen.append(position)
        if position == positions[1]:
            raise requests.Timeout("broken page")
        return {"items": [] if position == positions[-1] else [{"id": str(position)}]}
    monkeypatch.setattr(collector, "_get_page", fetch)
    stop = MagicMock(return_value=False)
    result = collector._collect_record_files(task, None, datetime.now(), stop, allow_partial=True)
    assert seen == positions
    assert result.record_count == 2
    assert all(Path(path).is_file() for path in result.file_paths)
    assert result.discovery_complete is True
    assert result.completed_safely is False
    assert result.pending_requests[0]["params"][param] == positions[1]
    assert [] in [call.args[0] for call in stop.call_args_list]


def test_consecutive_failure_limit_leaves_unknown_tail(tmp_path, monkeypatch):
    task = task_for(tmp_path)
    fetch = MagicMock(side_effect=requests.Timeout("offline"))
    monkeypatch.setattr(collector, "_get_page", fetch)
    result = ApiCollectionResult()
    assert list(collector._iter_pages(task, None, recovery_result=result)) == []
    assert fetch.call_count == 3
    assert len(result.pending_requests) == 3
    assert result.discovery_complete is False


def test_watchlist_iteration_does_not_skip_failed_pages(tmp_path, monkeypatch):
    monkeypatch.setattr(collector, "_get_page", MagicMock(side_effect=requests.Timeout("offline")))
    with pytest.raises(requests.Timeout):
        list(collector._iter_pages(task_for(tmp_path), None))


def test_targeted_retry_fetches_only_saved_request_and_completes_after_write(tmp_path, monkeypatch):
    task = task_for(tmp_path)
    item = collector._pending_page(task, {"page": 2001, "category": "news"}, "timeout")
    fetch = MagicMock(return_value={"items": [{"id": "recovered"}]})
    monkeypatch.setattr(collector, "_get_page", fetch)
    result = collector._collect_record_files(task, None, datetime.now(), retry_items=[item], allow_partial=True)
    fetch.assert_called_once_with(task, item["params"], None)
    assert result.completed_request_keys == [item["record_key"]]
    assert result.record_count == 1
    assert result.completed_safely is True


def test_targeted_retry_failure_keeps_request_pending(tmp_path, monkeypatch):
    task = task_for(tmp_path)
    item = collector._pending_page(task, {"page": 2001}, "timeout")
    monkeypatch.setattr(collector, "_get_page", MagicMock(side_effect=requests.Timeout("still broken")))
    result = collector._collect_record_files(task, None, datetime.now(), retry_items=[item], allow_partial=True)
    assert result.completed_request_keys == []
    assert result.pending_requests[0]["record_key"] == item["record_key"]
    assert result.completed_safely is False


def test_changed_configuration_rejects_pending_page(tmp_path):
    task = task_for(tmp_path)
    item = collector._pending_page(task, {"page": 2}, "timeout")
    task.url = "https://example.test/replacement"
    with pytest.raises(ValueError, match="configuration"):
        list(collector._retry_record_pages(task, None, [item], ApiCollectionResult()))


@pytest.mark.parametrize("write_mode", ["single_jsonl", "list_detail"])
def test_known_shortfall_blocks_watchlist_snapshot(tmp_path, monkeypatch, write_mode):
    task = task_for(tmp_path)
    task.write_mode = write_mode
    transport = MagicMock()
    monkeypatch.setattr(collector, "_build_transport", lambda task: transport)
    monkeypatch.setattr(collector, "_startup_probe", lambda *args: 2)
    monkeypatch.setattr(collector, "_iter_pages", lambda *args: iter([[{"id": "one"}]]))
    profiles = MagicMock()
    monkeypatch.setattr(collector, "_fetch_profiles", profiles)
    with pytest.raises(RuntimeError, match="Incomplete API snapshot"):
        collector.collect_source(task)
    profiles.assert_not_called()


def test_unknown_total_does_not_block_snapshot(tmp_path):
    collector._check_completeness(task_for(tmp_path), 1, 0, strict=True)
