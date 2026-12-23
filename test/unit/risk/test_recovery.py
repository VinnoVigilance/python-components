"""Verify failed-ID recovery without a database or model weights."""

from contextlib import nullcontext
from datetime import date
from unittest.mock import MagicMock

import pytest

from pipelines.riskCategoryPipeline import _parse_args
from repositories import jobStateRepository
from services.risk import processing


def item(work_id, subject_id=5):
    return dict(id=work_id, subject_id=subject_id, source_record_id=work_id + 100,
                action="UPDATE")


def saved_item(work_id=2, effective_date="2026-10-02"):
    return dict(item=item(work_id), mode="incremental", effective_date=effective_date,
                dataset_code=None, attempts=3, error="failed", error_type="ValueError")


@pytest.fixture
def runtime(monkeypatch):
    repository = MagicMock()
    repository.latest_risk_date.return_value = date(2026, 10, 1)
    records = {date(2026, 10, 2): [item(2)], date(2026, 10, 20): [item(20)]}
    repository.find_scan_end.side_effect = lambda cursor, mode, day: max(
        (row["id"] for row in records.get(day, [])), default=0)
    repository.find_delta_batch.side_effect = lambda connection, day, after, end, size: [
        row for row in records.get(day, []) if after < row["id"] <= end
    ][:size]
    monkeypatch.setattr(processing, "advisory_job_lock", lambda _: nullcontext(True))
    monkeypatch.setattr(processing, "connection_pool", MagicMock())
    return repository, records


def test_failed_id_is_retried_even_outside_new_destination_window(runtime, monkeypatch):
    repository, _ = runtime
    broken = True
    visited = []

    def process(connection, repo, work, mode, classify, *, subject):
        visited.append(work["id"])
        if work["id"] == 2 and broken:
            raise ValueError("temporary failure")
        return "skipped"

    monkeypatch.setattr(processing, "_process", process)
    result = processing.run("media", repository, 1, effective_date=date(2026, 10, 20))
    assert visited == [2, 2, 2, 20]
    assert result["run_status"] == "PARTIAL"
    state = jobStateRepository.load_state("risk", "media")
    assert state["next_date"] == "2026-10-21"
    assert set(state["items"]) == {"incremental:2"}
    assert state["items"]["incremental:2"]["item"] == item(2)
    assert state["items"]["incremental:2"]["effective_date"] == "2026-10-02"

    broken = False
    repository.latest_risk_date.return_value = date(2026, 10, 21)
    visited.clear()
    repository.find_delta_batch.reset_mock()
    result = processing.run("media", repository, 1, effective_date=date(2026, 10, 21))
    assert visited == [2]
    assert result["retried_count"] == 1
    assert result["pending_count"] == 0
    assert result["run_status"] == "SUCCESS"
    assert [day["effective_date"] for day in result["dates"]] == [date(2026, 10, 21)]
    repository.find_delta_batch.assert_not_called()
    assert jobStateRepository.load_state("risk", "media")["next_date"] == "2026-10-22"


def test_exhausted_retry_remains_queued_while_new_dates_advance(runtime, monkeypatch):
    repository, _ = runtime
    repository.latest_risk_date.return_value = date(2026, 10, 21)
    jobStateRepository.save_state("risk", "media", {
        "next_date": "2026-10-21", "items": {"incremental:2": saved_item()},
    })
    process = MagicMock(side_effect=ValueError("still broken"))
    monkeypatch.setattr(processing, "_process", process)
    result = processing.run("media", repository, 1, effective_date=date(2026, 10, 21))
    state = jobStateRepository.load_state("risk", "media")
    assert state["items"]["incremental:2"]["attempts"] == 6
    assert state["next_date"] == "2026-10-22"
    assert result["pending_count"] == 1
    assert result["run_status"] != "SUCCESS"
    assert process.call_count == 3


def test_interruption_preserves_only_the_interrupted_day(runtime, monkeypatch):
    repository, _ = runtime
    monkeypatch.setattr(processing, "_process", MagicMock(side_effect=processing.ClassifierLoadError("missing")))
    with pytest.raises(processing.ClassifierLoadError):
        processing.run("media", repository, 1, effective_date=date(2026, 10, 20))
    state = jobStateRepository.load_state("risk", "media")
    assert state["next_date"] == "2026-10-02"
    assert state["inflight_date"] == "2026-10-02"
    assert "replay_from" not in state
    process = MagicMock(return_value="skipped")
    monkeypatch.setattr(processing, "_process", process)
    processing.run("media", repository, 1, effective_date=date(2026, 10, 20))
    assert [call.args[2]["id"] for call in process.call_args_list] == [2, 20]
    assert "inflight_date" not in jobStateRepository.load_state("risk", "media")


def test_limited_day_retains_its_scan_marker(runtime, monkeypatch):
    repository, records = runtime
    records[date(2026, 10, 2)].append(item(3))
    monkeypatch.setattr(processing, "_process", MagicMock(return_value="skipped"))
    result = processing.run("media", repository, 1, effective_date=date(2026, 10, 20), max_rows=1)
    state = jobStateRepository.load_state("risk", "media")
    assert result["run_status"] == "LIMIT_REACHED"
    assert state["next_date"] == "2026-10-02"
    assert state["inflight_date"] == "2026-10-02"
    assert state["items"] == {}


def test_retry_uses_row_budget_before_new_scans(runtime, monkeypatch):
    repository, _ = runtime
    jobStateRepository.save_state("risk", "media", {
        "next_date": "2026-10-21", "items": {"incremental:2": saved_item()},
    })
    monkeypatch.setattr(processing, "_process", MagicMock(return_value="skipped"))
    result = processing.run("media", repository, 1, effective_date=date(2026, 10, 21), max_rows=1)
    assert result["retried_count"] == 1
    assert result["processed_count"] == 1
    assert result["run_status"] == "LIMIT_REACHED"
    assert jobStateRepository.load_state("risk", "media")["next_date"] == "2026-10-21"
    repository.find_scan_end.assert_not_called()


def test_future_pending_item_is_preserved_for_later_target(runtime, monkeypatch):
    repository, _ = runtime
    repository.latest_risk_date.return_value = date(2026, 10, 21)
    jobStateRepository.save_state("risk", "media", {
        "next_date": "2026-10-21", "items": {"incremental:22": saved_item(22, "2026-10-22")},
    })
    process = MagicMock()
    monkeypatch.setattr(processing, "_process", process)
    result = processing.run("media", repository, 1, effective_date=date(2026, 10, 21))
    process.assert_not_called()
    assert result["pending_count"] == 1
    assert result["run_status"] == "PARTIAL"


def test_queue_write_failure_cannot_advance_past_failed_date(runtime, monkeypatch):
    repository, _ = runtime
    save = jobStateRepository.save_state

    def fail_pending_write(kind, name, state):
        if state["items"]:
            raise OSError("disk unavailable")
        return save(kind, name, state)

    monkeypatch.setattr(jobStateRepository, "save_state", fail_pending_write)
    monkeypatch.setattr(processing, "_process", MagicMock(side_effect=ValueError("record failed")))
    with pytest.raises(OSError, match="disk unavailable"):
        processing.run("media", repository, 1, effective_date=date(2026, 10, 20))
    state = jobStateRepository.load_state("risk", "media")
    assert state["inflight_date"] == "2026-10-02"
    assert state["next_date"] == "2026-10-02"


def test_domain_queues_do_not_mix(runtime, monkeypatch):
    repository, _ = runtime
    jobStateRepository.save_state("risk", "watchlist", {"items": {"incremental:2": saved_item()}})
    process = MagicMock(return_value="skipped")
    monkeypatch.setattr(processing, "_process", process)
    result = processing.run("media", repository, 1, effective_date=date(2026, 10, 1))
    assert result["pending_count"] == 0
    assert "incremental:2" in jobStateRepository.load_state("risk", "watchlist")["items"]
    process.assert_not_called()


def test_empty_risk_database_requires_initial_without_seeding_state(runtime):
    repository, _ = runtime
    repository.latest_risk_date.return_value = None
    result = processing.run("media", repository, 1)
    assert result["run_status"] == "INITIAL_REQUIRED"
    assert jobStateRepository.load_state("risk", "media") is None
    repository.find_scan_end.assert_not_called()


def test_empty_days_advance_without_classifying(runtime):
    repository, records = runtime
    records.clear()
    classifier = MagicMock()
    result = processing.run("media", repository, 1, effective_date=date(2026, 10, 3), classifier=classifier)
    assert len(result["dates"]) == 3
    assert result["processed_count"] == 0
    assert jobStateRepository.load_state("risk", "media")["next_date"] == "2026-10-04"
    classifier.classify.assert_not_called()


@pytest.mark.parametrize("flag, mode", [("--initial", "initial"), ("--incremental", "incremental")])
def test_explicit_mode_aliases(flag, mode):
    assert _parse_args([flag]).mode == mode


def test_mode_aliases_are_mutually_exclusive():
    with pytest.raises(SystemExit):
        _parse_args(["--initial", "--incremental"])


@pytest.mark.parametrize("failures", [1, 3])
def test_record_retries_are_bounded_and_counted_once(runtime, monkeypatch, failures):
    repository, _ = runtime
    process = MagicMock(side_effect=[ValueError("temporary")] * failures + ["skipped"])
    monkeypatch.setattr(processing, "_process", process)
    result = processing._scan(MagicMock(), repository, "media", "incremental",
                              date(2026, 10, 2), None, 10, None, MagicMock())
    assert result["processed_count"] == 1
    assert process.call_count == min(failures + 1, 3)
    assert result["failed_count"] == int(failures == 3)





def test_media_scans_destination_window_even_with_saved_next_date(runtime, monkeypatch):
    repository, records = runtime
    start = date(2026, 10, 2)
    end = date(2026, 10, 4)
    repository.latest_risk_date.return_value = start
    connection = processing.connection_pool.getconn.return_value
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = (end,)
    records.clear()
    records.update({start: [item(30)], end: [item(10)]})
    jobStateRepository.save_state("risk", "media", {"next_date": end.isoformat()})
    process = MagicMock(return_value="skipped")
    monkeypatch.setattr(processing, "_process", process)

    result = processing.run("media", repository, 1)

    cursor.execute.assert_called_once_with("SELECT CURRENT_DATE")
    assert [entry["effective_date"] for entry in result["dates"]] == [
        start, date(2026, 10, 3), end,
    ]
    assert [entry.args[2]["id"] for entry in process.call_args_list] == [30, 10]


@pytest.mark.parametrize(("current_source_version", "risk_version", "outcome"), [
    (None, 2, "deleted"),
    (3, 2, "skipped"),
    (None, 3, "skipped"),
    (None, None, "skipped"),
])
def test_media_delete_protects_newer_results(
    current_source_version, risk_version, outcome,
):
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    repository = MagicMock()
    work = {**item(2), "action": "DELETE"}
    source = {"id": work["source_record_id"], "subject_id": work["subject_id"],
              "change_type": "DELETED", "version_no": 2}
    repository.find_source_version.return_value = source
    repository.find_current_source.return_value = (
        {**source, "id": 103, "version_no": current_source_version}
        if current_source_version is not None else None
    )
    repository.find_current_risk.return_value = (
        {"version_no": risk_version} if risk_version is not None else None
    )
    classify = MagicMock()

    assert processing._process(
        connection, repository, work, "incremental", classify, subject="media",
    ) == outcome

    classify.assert_not_called()
    if outcome == "deleted":
        repository.expire_current.assert_called_once_with(cursor, work["subject_id"])
    else:
        repository.expire_current.assert_not_called()


@pytest.mark.parametrize("subject", ["watchlist", "media"])
def test_scoped_initial_run_retries_only_its_dataset_after_unscoped_failure(
    runtime, monkeypatch, subject,
):
    repository, _ = runtime
    repository.find_scan_end.side_effect = None
    repository.find_scan_end.return_value = 2
    repository.find_current_batch.return_value = [
        {"id": 1, "subject_id": 101, "dataset_code": "OTHER_DATASET"},
        {"id": 2, "subject_id": 102, "dataset_code": "SELECTED_DATASET"},
    ]
    cursor = processing.connection_pool.getconn.return_value.cursor.return_value.__enter__.return_value
    cursor.fetchall.return_value = [(42, 7)]
    process = MagicMock(side_effect=ValueError("temporary failure"))
    monkeypatch.setattr(processing, "_process", process)

    result = processing.run(subject, repository, 1, mode="initial")

    assert result["pending_count"] == 2
    state = jobStateRepository.load_state("risk", subject)
    assert state["items"]["initial:1"]["dataset_code"] == "OTHER_DATASET"
    assert state["items"]["initial:2"]["dataset_code"] == "SELECTED_DATASET"

    repository.find_current_batch.reset_mock()
    process.reset_mock(side_effect=True)
    process.return_value = "skipped"
    result = processing.run(
        subject, repository, 1, mode="initial", dataset_code="SELECTED_DATASET", max_rows=1,
    )

    assert result["retried_count"] == 1
    assert result["pending_count"] == 1
    assert [call.args[2]["id"] for call in process.call_args_list] == [2]
    repository.find_current_batch.assert_not_called()
    assert set(jobStateRepository.load_state("risk", subject)["items"]) == {"initial:1"}
