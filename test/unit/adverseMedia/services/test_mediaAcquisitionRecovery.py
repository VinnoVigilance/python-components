from unittest.mock import MagicMock

import pytest

from services.adverseMediaPipeline import mediaAcquisitionService as module, mediaTodoService
from ingestion.apiCollector.models import ApiCollectionResult
from services.adverseMediaPipeline.mediaDiscoveryService import MediaDiscoveryService
from utils.jsonlRecordBuffer import JsonlRecordBuffer

pytestmark = pytest.mark.unit


@pytest.fixture
def service(monkeypatch):
    monkeypatch.setattr(module.MediaAcquisitionService, "_validate_source_config", lambda *args: None)
    monkeypatch.setattr(module.MediaAcquisitionService, "_resolve_lookup_values", lambda *args, **kwargs: {"source_id": 1, "dataset_id": 2})
    monkeypatch.setattr(module.MediaAcquisitionService, "_persist_record", lambda *args, **kwargs: {**kwargs["record"], "is_duplicate": False})
    return module.MediaAcquisitionService()


def source():
    return {"source_name": "SRC", "dataset_name": "DATA", "url": "https://example.test/news",
            "discovery": {"policy": "stop_after_known", "threshold": 10}}


def test_interrupted_acquisition_keeps_original_mode_for_retry(service, monkeypatch):
    acquire = MagicMock(side_effect=RuntimeError("interrupted"))
    monkeypatch.setattr(service, "_acquire_source", acquire)
    with pytest.raises(RuntimeError, match="interrupted"):
        service.acquire(source(), "INITIAL")
    assert mediaTodoService.load_items("DATA")[0]["mode"] == "INITIAL"
    acquire.side_effect = None
    acquire.return_value = module.MediaSourceAcquisitionResult(completed_safely=True)
    result = service.acquire(source(), "RETRY")
    assert acquire.call_args.kwargs["mode"] == "INITIAL"
    assert acquire.call_args.kwargs["discovery_policy"] == "full_scan"
    assert result.acquisition_complete is True


@pytest.mark.parametrize("failures,targeted,expected", [(1, True, True), (2, True, False), (1, False, False)])
def test_source_marker_clears_only_when_failed_discovery_is_covered(service, monkeypatch, failures, targeted, expected):
    record = {"record_key": "listing", "failed": True}
    if targeted:
        record["discovery_retry_item"] = {"kind": "listing_page", "record_key": "listing"}
    monkeypatch.setattr(service, "_acquire_source", lambda **kwargs: module.MediaSourceAcquisitionResult(
        records=[record], discovery_failed_count=failures))
    assert service.acquire(source(), "INITIAL").acquisition_complete is expected


def test_api_retry_runs_only_saved_pages_and_preserves_other_processing_work(service, monkeypatch):
    page = {"kind": "api_page", "record_key": "api:2", "params": {"page": 2}}
    mediaTodoService.queue_items("DATA", [page])
    collect = MagicMock(return_value=module.MediaSourceAcquisitionResult(
        records=[{"record_key": "api:2", "discovery_retry_complete": True}], completed_safely=True))
    monkeypatch.setattr(service, "_collect_api_source", collect)
    monkeypatch.setattr(service, "_acquire_todo_items", lambda **kwargs: module.MediaSourceAcquisitionResult(
        records=[{"record_key": "older", "detail_file_path": "older.json"}], completed_safely=True))
    config = {**source(), "acquisition": {"type": "api"}}
    result = service.acquire(config, "RETRY")
    assert collect.call_args.kwargs["retry_items"] == [page]
    assert [record["record_key"] for record in result.records] == ["api:2", "older"]
    assert result.acquisition_complete is None


def test_retry_merge_does_not_modify_reusable_source_spool(service, monkeypatch, tmp_path):
    path = tmp_path / "records.jsonl"
    buffer = JsonlRecordBuffer(path, reset=True)
    buffer.append({"record_key": "source", "detail_file_path": "source.html"})
    buffer.close()
    original = path.read_bytes()
    mediaTodoService.queue_items("DATA", [{"kind": "acquisition", "record_key": mediaTodoService.ACQUISITION_KEY, "mode": "INITIAL"}])
    monkeypatch.setattr(service, "_acquire_source", lambda **kwargs: module.MediaSourceAcquisitionResult(
        records=JsonlRecordBuffer(path), record_spool_path=str(path), completed_safely=True))
    monkeypatch.setattr(service, "_acquire_todo_items", lambda **kwargs: module.MediaSourceAcquisitionResult(
        records=[{"record_key": "pending", "detail_file_path": "pending.html"}],
        record_spool_path="retry.jsonl", completed_safely=True))
    result = service.acquire(source(), "RETRY")
    assert path.read_bytes() == original
    assert [record["record_key"] for record in result.records] == ["source", "pending"]
    assert result.additional_spool_paths == ["retry.jsonl"]
    result.records.close()


def test_failed_page_and_invalid_identity_break_consecutive_known_streak(monkeypatch):
    config = {**source(), "identity": {"record_key": {"fields": ["id"]}}}
    discovery = MediaDiscoveryService(None, 1, 2, config, True, known_threshold=2)
    monkeypatch.setattr("services.adverseMediaPipeline.mediaDiscoveryService.exists_by_record_key", lambda **kwargs: True)
    check = module.MediaAcquisitionService._build_api_stop_check(discovery, config)
    assert check([{"id": "first"}]) is False
    assert check([]) is False
    assert check([{"id": "second"}]) is False
    assert check([{}]) is False
    assert discovery.identity_failure_count == 1
    assert check([{"id": "third"}]) is False
    assert check([{"id": "fourth"}]) is True


def test_api_pending_request_keeps_failure_metadata(monkeypatch):
    config = {**source(), "api_config": {"write_mode": "record_files"}}
    item = {"kind": "api_page", "record_key": "api:2", "url": config["url"], "params": {"page": 2}}
    mediaTodoService.queue_items("DATA", [{**item, "attempts": 2, "first_failed_at": "original"}])
    monkeypatch.setattr(module, "collect_artifacts", lambda *args, **kwargs: ApiCollectionResult(
        completed_safely=False, pending_requests=[item]))
    result = module.MediaAcquisitionService._collect_api_source(config, 1, 2, False, 10, retry_items=[item])
    [pending] = mediaTodoService.load_items("DATA")
    assert pending["attempts"] == 3
    assert pending["first_failed_at"] == "original"
    assert pending["error_stage"] == "DISCOVERY"
    assert result.discovery_complete is True
    assert result.completed_safely is False


@pytest.mark.parametrize("discovery_complete,expected", [(None, False), (False, False), (True, True)])
def test_listing_continuation_preserves_pending_until_discovery_is_complete(
    service, monkeypatch, discovery_complete, expected,
):
    page = {"kind": "listing_page", "record_key": "listing:2", "url": source()["url"] + "?page=2"}
    mediaTodoService.queue_items("DATA", [page])
    failed = {"record_key": page["record_key"], "failed": True, "discovery_retry_item": page}
    acquire = MagicMock(return_value=module.MediaSourceAcquisitionResult(
        records=[failed], discovery_failed_count=1,
        stop_reason="LISTING_CONTINUATION_PENDING", discovery_complete=discovery_complete,
    ))
    monkeypatch.setattr(service, "_acquire_source", acquire)

    result = service.acquire(source(), "INITIAL")
    assert result.acquisition_complete is expected
    mediaTodoService.update_items("DATA", [], [], acquisition_complete=result.acquisition_complete)
    pending = {item["record_key"]: item for item in mediaTodoService.load_items("DATA")}
    assert page["record_key"] in pending
    assert (mediaTodoService.ACQUISITION_KEY in pending) is (not expected)

    if not expected:
        acquire.return_value = module.MediaSourceAcquisitionResult(
            completed_safely=True, discovery_complete=True)
        monkeypatch.setattr(service, "_acquire_todo_items", lambda **kwargs:
                            module.MediaSourceAcquisitionResult(completed_safely=True))
        recovered = service.acquire(source(), "RETRY")
        assert acquire.call_args.kwargs["mode"] == "INITIAL"
        assert acquire.call_args.kwargs["discovery_policy"] == "full_scan"
        assert recovered.acquisition_complete is True
