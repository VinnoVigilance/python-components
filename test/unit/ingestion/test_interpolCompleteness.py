"""Contracts for configured API snapshot completeness allowances."""

from unittest.mock import patch

import pytest

from ingestion.apiCollector import collector
from ingestion.apiCollector.models import ApiCollectorTask
from pipelines.watchlistConfigs import WATCHLIST_CONFIGS


pytestmark = pytest.mark.unit


def test_interpol_config_accepts_at_most_one_percent_missing():
    task = ApiCollectorTask.from_config(WATCHLIST_CONFIGS["INTERPOL-RED-NOTICES"])
    assert task.max_missing_percent == 1
    collector._check_completeness(task, 6310, 6373, strict=True)
    with pytest.raises(RuntimeError, match="missing 64; limit is 63"):
        collector._check_completeness(task, 6309, 6373, strict=True)


@pytest.mark.parametrize("total", [0, -1, None, True, "6373"])
def test_unusable_total_fails_closed(total):
    task = ApiCollectorTask(url="https://example.org", source_name="test",
                            list_name="test", max_missing_records=100)
    with pytest.raises(RuntimeError, match="positive integer"):
        collector._check_completeness(task, 1, total, strict=True)


@pytest.mark.parametrize("limit", [-1, 1.5, True, "100"])
def test_invalid_allowance_is_rejected(limit):
    config = {"url": "https://example.org", "source_name": "test",
              "api_config": {"max_missing_records": limit}}
    with pytest.raises(ValueError, match="non-negative integer"):
        ApiCollectorTask.from_config(config)


@pytest.mark.parametrize("total, succeeds", [(102, True), (103, False)])
def test_allowance_is_checked_before_fetching_profiles(tmp_path, total, succeeds):
    from datetime import datetime

    task = ApiCollectorTask(url="https://example.org", source_name="test",
                            list_name="test", download_dir=str(tmp_path),
                            max_missing_records=100)
    with patch.object(collector, "_startup_probe", return_value=total), \
         patch.object(collector, "_iter_pages", return_value=iter([[{"id": 1}, {"id": 2}]])), \
         patch.object(collector, "_fetch_profiles", return_value=2) as profiles:
        if succeeds:
            collector._collect_list_detail(task, object(), datetime.now())
            profiles.assert_called_once()
        else:
            with pytest.raises(RuntimeError, match="missing 101"):
                collector._collect_list_detail(task, object(), datetime.now())
            profiles.assert_not_called()
