"""Wiring test for pipelines.mediaPipeline.run_media_pipeline.

Every service is mocked, so what is under test is the orchestration itself:
each acquired record is processed independently, a failure in one record is
isolated (that record is marked FAILED and the rest still process), an
acquisition failure short-circuits before normalization/core, and unknown or
disabled datasets are rejected up front.
"""

import os
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

# Config-reading modules import at module load; give harmless dummies (a real
# .env value still wins via setdefault). Every real service call is mocked.
os.environ.setdefault("DB_PASSWORD", "test_dummy")
os.environ.setdefault("STORAGE_SECRET_KEY_INGESTION", "test_dummy")
os.environ.setdefault("ELASTICSEARCH_PASSWORD", "test_dummy")

pytest.importorskip("boto3", reason="media pipeline stack (boto3) not installed")

import pipelines.mediaPipeline as mp  # noqa: E402

pytestmark = pytest.mark.unit


def _config(enabled=True):
    return {
        "global": {},
        "sources": {
            "TEST_DATASET": {
                "enabled": enabled,
                "dataset_category": "News",
            }
        },
    }


def _acquisition(records):
    return SimpleNamespace(
        source_id=1,
        dataset_id=2,
        discovered_count=len(records),
        stored_count=len(records),
        duplicate_count=0,
        failed_count=sum(1 for r in records if r.get("failed")),
        acquired_count=len(records),
        known_count=0,
        new_count=len(records),
        selected_detail_count=len(records),
        missing_detail_count=0,
        discovery_failed_count=0,
        identity_failure_count=0,
        reached_source_end=True,
        stop_reason="SOURCE_EXHAUSTED",
        completed_safely=True,
        records=records,
    )


def _wire(monkeypatch, records, normalize_side_effect=None):
    """Replace every service the orchestrator touches with a mock."""
    monkeypatch.setattr(mp, "load_media_config", lambda: _config())
    monkeypatch.setattr(
        mp.PipelineVersionService, "resolve", MagicMock(return_value="v1")
    )

    acquisition = MagicMock()
    acquisition.acquire.return_value = _acquisition(records)
    monkeypatch.setattr(mp, "MediaAcquisitionService", MagicMock(return_value=acquisition))

    raw = MagicMock()
    raw.process_acquired_record.side_effect = (
        lambda source_config, acquired_record: [{"raw": acquired_record["record_key"]}]
    )
    monkeypatch.setattr(mp, "MediaRawRecordService", MagicMock(return_value=raw))

    normalization = MagicMock()
    if normalize_side_effect is not None:
        normalization.normalize.side_effect = normalize_side_effect
    else:
        normalization.normalize.return_value = {"payload": True}
    monkeypatch.setattr(
        mp, "MediaNormalizationService", MagicMock(return_value=normalization)
    )

    core = MagicMock()
    core.process.return_value = {
        "inserted": True,
        "content_hash": "hash",
        "core_record_id": 99,
    }
    monkeypatch.setattr(mp, "MediaCoreService", MagicMock(return_value=core))

    identity = MagicMock()
    identity.generate_record_key.return_value = "generated-key"
    identity.extract_external_id.return_value = "ext-id"
    monkeypatch.setattr(mp, "MediaIdentityService", identity)

    return SimpleNamespace(
        acquisition=acquisition, raw=raw, normalization=normalization,
        core=core, identity=identity,
    )


class TestMediaPipelineWiring:

    @pytest.mark.parametrize("normalization_fails", [False, True])
    def test_attachment_errors_reach_retry_queue_without_mutating_acquired_record(self, tmp_path, monkeypatch, normalization_fails):
        import json
        from utils.jsonlRecordBuffer import JsonlRecordBuffer

        records = JsonlRecordBuffer(tmp_path / "records.jsonl")
        try:
            records.append({"record_key": "entry", "media_file_id": 10, "retry_listing": True,
                            "extracted": {"DocumentErrors": []}})
            mocks = _wire(monkeypatch, records,
                          normalize_side_effect=ValueError("mapping failed") if normalization_fails else None)
            errors = [{"url": "https://court.example/order.pdf", "stage": "parse", "error": "OCR failed"}]
            mocks.raw.process_acquired_record.side_effect = lambda **_: [{"DocumentErrors": errors}]
            result = mp.run_media_pipeline("TEST_DATASET", mode="INCREMENTAL")
            assert result["records"][0]["document_errors"] == errors
            assert json.loads(records.path.read_text(encoding="utf-8"))["extracted"]["DocumentErrors"] == []
            [pending] = mp.mediaTodoService.load_items("TEST_DATASET")
            assert pending["kind"] == "list_only"
            assert pending["error"] == errors
        finally:
            records.close()

    def test_unknown_dataset_raises(self, monkeypatch):
        monkeypatch.setattr(mp, "load_media_config", lambda: _config())
        monkeypatch.setattr(
            mp.PipelineVersionService, "resolve", MagicMock(return_value="v1")
        )
        with pytest.raises(ValueError, match="Unknown Media dataset"):
            mp.run_media_pipeline(
                "NOPE",
                mode="INCREMENTAL",
            )

    def test_disabled_dataset_raises(self, monkeypatch):
        monkeypatch.setattr(mp, "load_media_config", lambda: _config(enabled=False))
        monkeypatch.setattr(
            mp.PipelineVersionService, "resolve", MagicMock(return_value="v1")
        )
        with pytest.raises(ValueError, match="disabled"):
            mp.run_media_pipeline(
                "TEST_DATASET",
                mode="INCREMENTAL",
            )

    def test_all_records_processed_and_inserted(self, monkeypatch):
        mocks = _wire(monkeypatch, [
            {"record_key": "a", "media_file_id": 10},
            {"record_key": "b", "media_file_id": 11},
        ])

        result = mp.run_media_pipeline(
            "TEST_DATASET",
            mode="INCREMENTAL",
        )

        assert result["processed_count"] == 2
        assert result["core_inserted_count"] == 2
        assert result["processing_failed_count"] == 0
        assert result["dataset_code"] == "TEST_DATASET"
        assert result["source_id"] == 1
        assert result["dataset_id"] == 2
        assert result["mode"] == "INCREMENTAL"
        assert result["run_status"] == "SUCCESS"
        assert result["total_failed_count"] == 0
        assert mocks.core.process.call_count == 2
        mocks.acquisition.acquire.assert_called_once_with(
            source_config={**_config()["sources"]["TEST_DATASET"], "dataset_code": "TEST_DATASET"},
            mode="INCREMENTAL",
        )

    def test_one_record_failure_is_isolated(self, monkeypatch):
        # The 2nd record's normalization raises: it is marked FAILED while the
        # 1st and 3rd still insert -- the core reason media records process
        # independently.
        mocks = _wire(
            monkeypatch,
            [
                {"record_key": "a", "media_file_id": 10},
                {"record_key": "b", "media_file_id": 11},
                {"record_key": "c", "media_file_id": 12},
            ],
            normalize_side_effect=[{"ok": 1}, ValueError("boom"), {"ok": 3}],
        )

        result = mp.run_media_pipeline(
            "TEST_DATASET",
            mode="INCREMENTAL",
        )

        assert result["processed_count"] == 2
        assert result["core_inserted_count"] == 2
        assert result["processing_failed_count"] == 1
        assert result["run_status"] == "PARTIAL"
        assert result["total_failed_count"] == 1
        mocks.core.mark_failed.assert_called_once_with(media_file_id=11)

        statuses = {r["record_key"]: r["status"] for r in result["records"]}
        assert statuses == {
            "a": "INSERTED", "b": "PROCESSING_FAILED", "c": "INSERTED",
        }

    def test_acquisition_failed_record_short_circuits(self, monkeypatch):
        mocks = _wire(monkeypatch, [
            {"record_key": "a", "media_file_id": 10},
            {"record_key": "bad", "media_file_id": 11, "failed": True, "error": "download"},
        ])

        result = mp.run_media_pipeline(
            "TEST_DATASET",
            mode="INCREMENTAL",
        )

        assert result["processed_count"] == 1
        # a failed acquisition never reaches normalization or core
        assert mocks.core.process.call_count == 1
        statuses = {r["record_key"]: r["status"] for r in result["records"]}
        assert statuses["bad"] == "ACQUISITION_FAILED"
        assert result["acquisition_failed_count"] == 1
        assert result["processing_failed_count"] == 0
        assert result["run_status"] == "PARTIAL"

    def test_invalid_mode_is_rejected_before_work(self):
        with pytest.raises(ValueError, match="Unknown Media run mode"):
            mp.run_media_pipeline(
                "TEST_DATASET",
                mode="WRONG",
            )

    def test_initial_mode_is_passed_to_acquisition(self, monkeypatch):
        mocks = _wire(
            monkeypatch,
            [{"record_key": "a", "media_file_id": 10}],
        )

        result = mp.run_media_pipeline(
            "TEST_DATASET",
            mode="initial",
        )

        assert result["mode"] == "INITIAL"
        mocks.acquisition.acquire.assert_called_once_with(
            source_config={**_config()["sources"]["TEST_DATASET"], "dataset_code": "TEST_DATASET"},
            mode="INITIAL",
        )

    def test_global_acquisition_defaults_apply_to_every_source_and_allow_override(
        self, monkeypatch,
    ):
        mocks = _wire(monkeypatch, [{"record_key": "a", "media_file_id": 10}])
        config = _config()
        config["global"] = {
            "acquisition": {
                "crawler_settings": {"record_spool": True, "raw_workers": 4}
            }
        }
        config["sources"]["TEST_DATASET"]["acquisition"] = {
            "crawler_settings": {"raw_workers": 2}
        }
        monkeypatch.setattr(mp, "load_media_config", lambda: config)

        mp.run_media_pipeline("TEST_DATASET", mode="INITIAL")

        resolved = mocks.acquisition.acquire.call_args.kwargs["source_config"]
        assert resolved["acquisition"]["crawler_settings"] == {
            "record_spool": True,
            "raw_workers": 2,
        }

    def test_reprocess_uses_raw_loader_not_acquisition(
        self,
        monkeypatch,
    ):
        mocks = _wire(
            monkeypatch,
            [{"record_key": "a", "media_file_id": 10}],
        )

        reprocessing = MagicMock()
        reprocessing.load.return_value = _acquisition(
            [{"record_key": "a", "media_file_id": 10}]
        )
        monkeypatch.setattr(
            mp,
            "MediaReprocessingService",
            MagicMock(return_value=reprocessing),
        )

        result = mp.run_media_pipeline(
            "TEST_DATASET",
            mode="REPROCESS",
        )

        assert result["mode"] == "REPROCESS"
        mocks.acquisition.acquire.assert_not_called()
        reprocessing.load.assert_called_once_with(
            source_config={**_config()["sources"]["TEST_DATASET"], "dataset_code": "TEST_DATASET"},
        )

    def test_incomplete_discovery_is_not_reported_as_success(
        self,
        monkeypatch,
    ):
        mocks = _wire(
            monkeypatch,
            [{"record_key": "a", "media_file_id": 10}],
        )
        mocks.acquisition.acquire.return_value.completed_safely = False
        mocks.acquisition.acquire.return_value.stop_reason = "UNEXPECTED_STOP"

        result = mp.run_media_pipeline(
            "TEST_DATASET",
            mode="INITIAL",
        )

        assert result["run_status"] == "PARTIAL"
        assert result["stop_reason"] == "UNEXPECTED_STOP"
        assert mp.media_pipeline_exit_code(result) == 2

    def test_unaccounted_record_is_not_reported_as_success(self, monkeypatch):
        mocks = _wire(
            monkeypatch,
            [
                {"record_key": "a", "media_file_id": 10},
                {"record_key": "b", "media_file_id": 11},
            ],
        )
        mocks.acquisition.acquire.return_value.stored_count = 1

        result = mp.run_media_pipeline("TEST_DATASET", mode="INITIAL")

        assert result["run_status"] == "PARTIAL"
        assert result["stop_reason"] == "COUNT_RECONCILIATION_FAILED"
        assert result["acquisition_completed_safely"] is False
        assert result["count_reconciliation"]["persistence_delta"] == 1
        assert result["failure_summary"]["COUNT_RECONCILIATION_FAILED"] == 1
        assert mp.media_pipeline_exit_code(result) == 2

    @pytest.mark.parametrize(
        ("status", "expected"),
        [
            ("SUCCESS", 0),
            ("PARTIAL", 2),
            ("FAILED", 2),
        ],
    )
    def test_cli_exit_code_reflects_run_status(
        self,
        status,
        expected,
    ):
        assert mp.media_pipeline_exit_code(
            {"run_status": status}
        ) == expected


class TestMediaTodoList:

    def test_document_error_marks_run_partial_and_queues_fresh_fetch(self, monkeypatch):
        record = {"record_key": "notice", "media_file_id": 10,
                  "extracted": {"SourceURL": "https://example.test/notice"}}
        mocks = _wire(monkeypatch, [record])
        config = _config()
        config["sources"]["TEST_DATASET"]["document_download"] = {"refetch_on_document_error": True}
        monkeypatch.setattr(mp, "load_media_config", lambda: config)
        mocks.raw.process_acquired_record.side_effect = lambda **_: [{"DocumentErrors": [
            {"stage": "parse", "error": "OCR failed"}]}]
        result = mp.run_media_pipeline("TEST_DATASET", mode="INCREMENTAL")
        assert result["run_status"] == "PARTIAL"
        assert result["total_failed_count"] == 1
        assert result["failure_summary"]["DOCUMENT_ERROR"] == 1
        [item] = mp.mediaTodoService.load_items("TEST_DATASET")
        assert item["kind"] == "fetch"
        assert item["detail_url"] == "https://example.test/notice"

    def test_failed_records_go_to_the_todo_list(self, monkeypatch):
        from services.adverseMediaPipeline import mediaTodoService

        _wire(monkeypatch, [
            {"record_key": "a", "media_file_id": 10},
            {"record_key": "bad", "failed": True, "error": "timeout",
             "detail_url": "https://example.com/bad"},
        ])

        result = mp.run_media_pipeline("TEST_DATASET", mode="INCREMENTAL")

        assert result["todo_added_count"] == 1
        assert result["todo_pending_count"] == 1
        [item] = mediaTodoService.load_items("TEST_DATASET")
        assert item["kind"] == "fetch"
        assert item["detail_url"] == "https://example.com/bad"

    def test_retry_mode_is_passed_to_acquisition(self, monkeypatch):
        mocks = _wire(monkeypatch, [{"record_key": "a", "media_file_id": 10}])

        result = mp.run_media_pipeline("TEST_DATASET", mode="RETRY")

        assert result["mode"] == "RETRY"
        assert mocks.acquisition.acquire.call_args.kwargs["mode"] == "RETRY"


def test_completed_discovery_hands_off_failed_child_and_cleans_retry_spools(monkeypatch, tmp_path):
    todo = mp.mediaTodoService
    todo.queue_items("TEST_DATASET", [
        {"kind": "acquisition", "record_key": todo.ACQUISITION_KEY},
        {"kind": "api_page", "record_key": "api:2"},
    ])
    records = [
        {"record_key": "child", "failed": True, "detail_url": "https://example.test/child", "error": "timeout"},
        {"record_key": "api:2", "discovery_retry_complete": True},
    ]
    mocks = _wire(monkeypatch, records)
    acquisition = mocks.acquisition.acquire.return_value
    acquisition.acquisition_complete = True
    acquisition.stored_count = 0
    paths = [tmp_path / "retry.jsonl", tmp_path / "retry.manifest.json"]
    for path in paths:
        path.write_text("{}", encoding="utf-8")
    acquisition.additional_spool_paths = [str(path) for path in paths]

    result = mp.run_media_pipeline("TEST_DATASET", mode="RETRY")

    items = todo.load_items("TEST_DATASET")
    assert [item["record_key"] for item in items] == ["child"]
    assert items[0]["kind"] == "fetch"
    assert result["todo_pending_count"] == 1
    assert all(not path.exists() for path in paths)
