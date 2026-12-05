import os

from unittest.mock import (
    MagicMock,
)

import pytest


pytest.importorskip(
    "boto3",
    reason=(
        "Full pipeline stack "
        "(boto3) not installed"
    ),
)

os.environ.setdefault(
    "DB_PASSWORD",
    "test_dummy",
)

os.environ.setdefault(
    "STORAGE_SECRET_KEY_INGESTION",
    "test_dummy",
)


from services.adverseMediaPipeline import (  # noqa: E402
    mediaAcquisitionService as module,
)


from ingestion.apiCollector.models import ApiCollectionResult

pytestmark = pytest.mark.unit


def _mock_database(
    monkeypatch,
):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor

    connection_pool = MagicMock()

    connection_pool.getconn.return_value = (
        connection
    )

    monkeypatch.setattr(
        module,
        "connection_pool",
        connection_pool,
    )

    discovery_service = MagicMock()
    discovery_service.stop_reason = None
    discovery_service.get_summary.return_value = {
        "discovered_count": 1, "known_count": 0, "new_count": 1,
        "reached_source_end": True, "stop_reason": "SOURCE_EXHAUSTED",
        "completed_safely": True,
    }

    discovery_service_class = MagicMock(
        return_value=discovery_service
    )

    monkeypatch.setattr(
        module,
        "MediaDiscoveryService",
        discovery_service_class,
    )

    return (
        connection,
        connection_pool,
        discovery_service,
        discovery_service_class,
    )


def _amlc_style_config():
    """discovery.policy=full_scan -- the AMLC shape."""

    return {
        "source_name": "AMLC",
        "dataset_name": "AMLC_NEWS_AND_ANNOUNCEMENTS",
        "url": "https://www.amlc.gov.ph/api/news/combined/feed",
        "acquisition": {
            "type": "api",
            "download_method": "API",
        },
        "discovery": {
            "policy": "full_scan",
        },
        "api_config": {
            "write_mode": "record_files",
            "record_id_path": "id",
        },
        "identity": {
            "record_key": {
                "fields": [
                    "source_name",
                    "dataset_name",
                    "content_id",
                ],
            },
        },
    }


def _ukgov_style_config():
    """discovery.policy=stop_after_known -- the UK_GOV shape."""

    config = _amlc_style_config()

    config["source_name"] = "UK_GOV"
    config["dataset_name"] = "UK_GOV_NEWS_COMMUNICATIONS"

    config["discovery"] = {
        "policy": "stop_after_known",
        "threshold": 10,
    }

    return config


class TestCollectApiSourceWithoutStopAfterKnown:
    """stop_after_known=False -> every page is fetched, no DB lookups."""

    def test_does_not_touch_the_database(
        self,
        monkeypatch,
    ):
        (
            connection,
            connection_pool,
            discovery_service,
            discovery_service_class,
        ) = _mock_database(
            monkeypatch
        )

        collection_result = ApiCollectionResult()
        collection_result.file_paths = [
            "a.json",
            "b.json",
        ]

        collect_artifacts_mock = MagicMock(
            return_value=collection_result
        )

        monkeypatch.setattr(
            module,
            "collect_artifacts",
            collect_artifacts_mock,
        )

        result = (
            module.MediaAcquisitionService
            ._collect_api_source(
                source_config=_amlc_style_config(),
                source_id=1,
                dataset_id=2,
                stop_after_known=False,
                known_threshold=10,
            )
        )

        assert result.records == [
            {"detail_file_path": "a.json"},
            {"detail_file_path": "b.json"},
        ]

        connection_pool.getconn.assert_not_called()
        discovery_service_class.assert_not_called()

        collect_artifacts_mock.assert_called_once()

        assert collect_artifacts_mock.call_args.kwargs["stop_check"] is None
        assert collect_artifacts_mock.call_args.kwargs["allow_partial"] is True



class TestCollectApiSourceWithStopAfterKnown:
    """stop_after_known=True -> wires the consecutive-known checker."""

    def test_builds_discovery_service_and_passes_stop_check(
        self,
        monkeypatch,
    ):
        (
            connection,
            connection_pool,
            discovery_service,
            discovery_service_class,
        ) = _mock_database(
            monkeypatch
        )

        collection_result = ApiCollectionResult()
        collection_result.file_paths = [
            "a.json",
        ]

        collect_artifacts_mock = MagicMock(
            return_value=collection_result
        )

        monkeypatch.setattr(
            module,
            "collect_artifacts",
            collect_artifacts_mock,
        )

        result = (
            module.MediaAcquisitionService
            ._collect_api_source(
                source_config=_ukgov_style_config(),
                source_id=5,
                dataset_id=6,
                stop_after_known=True,
                known_threshold=10,
            )
        )

        assert result.records == [
            {"detail_file_path": "a.json"},
        ]

        discovery_service_class.assert_called_once_with(
            cursor=connection.cursor.return_value,
            source_id=5,
            dataset_id=6,
            source_config=_ukgov_style_config(),
            stop_after_known=True,
            known_threshold=10,
        )

        collect_artifacts_mock.assert_called_once()

        assert callable(
            collect_artifacts_mock.call_args.kwargs[
                "stop_check"
            ]
        )

        connection_pool.putconn.assert_called_once_with(
            connection
        )


class TestBuildApiStopCheck:
    """Direct unit tests of the consecutive-known counting callback."""

    def _discovery_service_returning(
        self,
        known_flags,
    ):
        """A fake MediaDiscoveryService.check_record_key sequence."""

        discovery_service = MagicMock()

        consecutive = {
            "count": 0,
        }

        def check_record_key(
            record_key,
        ):
            is_known = known_flags[
                check_record_key.calls
            ]

            check_record_key.calls += 1

            if is_known:
                consecutive["count"] += 1
            else:
                consecutive["count"] = 0

            return (
                is_known,
                consecutive["count"] >= 10,
            )

        check_record_key.calls = 0

        discovery_service.check_record_key.side_effect = (
            check_record_key
        )

        return discovery_service

    def test_stops_after_ten_known_in_a_row(self):
        source_config = _ukgov_style_config()

        # 5 new, then 10 known in a row -> must stop exactly there.
        known_flags = (
            [False] * 5
            + [True] * 10
            + [False] * 5
        )

        discovery_service = (
            self._discovery_service_returning(
                known_flags
            )
        )

        stop_check = (
            module.MediaAcquisitionService
            ._build_api_stop_check(
                discovery_service=discovery_service,
                source_config=source_config,
            )
        )

        items = [
            {"content_id": str(i)}
            for i in range(len(known_flags))
        ]

        assert stop_check(items) is True

        # Must not have looked past the 15th record (5 new + 10 known).
        assert (
            discovery_service.check_record_key.call_count
            == 15
        )

    def test_scattered_duplicates_never_reach_ten_in_a_row(self):
        source_config = _ukgov_style_config()

        known_flags = [
            False,
            True,
            False,
            True,
            False,
            True,
            False,
            True,
        ]

        discovery_service = (
            self._discovery_service_returning(
                known_flags
            )
        )

        stop_check = (
            module.MediaAcquisitionService
            ._build_api_stop_check(
                discovery_service=discovery_service,
                source_config=source_config,
            )
        )

        items = [
            {"content_id": str(i)}
            for i in range(len(known_flags))
        ]

        assert stop_check(items) is False

        assert (
            discovery_service.check_record_key.call_count
            == len(known_flags)
        )

    def test_missing_identity_field_is_skipped_not_fatal(self):
        source_config = _ukgov_style_config()

        discovery_service = MagicMock()

        discovery_service.check_record_key.side_effect = (
            [(True, False)] * 9 + [(True, True)]
        )

        stop_check = (
            module.MediaAcquisitionService
            ._build_api_stop_check(
                discovery_service=discovery_service,
                source_config=source_config,
            )
        )

        items = (
            [{"content_id": str(i)} for i in range(5)]
            + [{"title": "no content_id here"}]
            + [{"content_id": str(i)} for i in range(5, 10)]
        )

        result = stop_check(items)

        assert result is True
        discovery_service.record_identity_failure.assert_called_once_with()
        # The malformed record must have been skipped, not passed through
        # to the discovery service.
        assert (
            discovery_service.check_record_key.call_count
            == 10
        )


def test_uk_gov_record_files_are_named_by_content_id():
    """Raw files use the short unique content_id; long links overflowed the 255-byte file-name limit."""

    import yaml
    from pathlib import Path

    config_path = (
        Path(__file__).resolve().parents[4]
        / "config"
        / "mediaSources.yaml"
    )
    source = yaml.safe_load(
        config_path.read_text(encoding="utf-8")
    )["sources"]["UK_GOV_NEWS_COMMUNICATIONS"]

    assert source["api_config"]["record_id_path"] == "content_id"
    assert source["identity"]["external_id"]["field"] == "content_id"
