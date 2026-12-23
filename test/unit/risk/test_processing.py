"""Check risk assessment replacement decisions without a database."""

import unittest
from unittest.mock import MagicMock, patch

from services.risk.processing import _process, _scan, run


class ProcessingTests(unittest.TestCase):
    def setUp(self):
        self.connection = MagicMock()
        self.cursor = self.connection.cursor.return_value.__enter__.return_value
        self.repository = MagicMock()
        self.item = {"id": 205, "subject_id": "member-1", "source_record_id": 205,
                     "action": "UPDATE"}
        self.source = {"id": 205, "subject_id": "member-1", "version_no": 2,
                       "change_type": "UPDATED", "dataset_code": "EXAMPLE_LIST",
                       "payload": {"name": "Example"}}
        self.repository.find_current_source.return_value = self.source
        self.repository.find_source_version.return_value = self.source
        self.classify = MagicMock(return_value={"assessmentStatus": "CLASSIFIED",
                                                  "riskCategories": [], "reviewRequired": []})

    def test_same_result_on_new_source_version_creates_assessment(self):
        self.repository.find_current_risk.return_value = {
            "risk_details_hash": "same-hash", "version_no": 1,
        }
        with patch("services.risk.processing.calculate_record_hash", return_value="same-hash"):
            outcome = _process(self.connection, self.repository, self.item,
                               "incremental", self.classify)
        self.assertEqual(outcome, "versioned")
        self.repository.expire_current.assert_called_once_with(self.cursor, "member-1")
        self.repository.insert_risk.assert_called_once()

    def test_identical_result_and_source_version_skips(self):
        self.repository.find_current_risk.return_value = {
            "risk_details_hash": "same-hash", "version_no": 2, "source_record_id": 205,
        }
        with patch("services.risk.processing.calculate_record_hash", return_value="same-hash"):
            outcome = _process(self.connection, self.repository, self.item,
                               "incremental", self.classify)
        self.assertEqual(outcome, "skipped")
        self.repository.expire_current.assert_not_called()
        self.repository.insert_risk.assert_not_called()

    def test_delete_expires_without_loading_classifier(self):
        self.item["action"] = "DELETE"
        self.repository.find_current_risk.return_value = {"version_no": 2}
        outcome = _process(self.connection, self.repository, self.item,
                           "incremental", self.classify)
        self.assertEqual(outcome, "deleted")
        self.classify.assert_not_called()
        self.repository.expire_current.assert_called_once_with(self.cursor, "member-1")
        self.repository.insert_risk.assert_not_called()

    def test_historical_delta_is_classified_without_replacing_current_assessment(self):
        self.item["source_record_id"] = 204
        self.repository.find_source_version.return_value = {**self.source, "id": 204, "version_no": 1}
        self.repository.has_assessment.return_value = False
        outcome = _process(self.connection, self.repository, self.item,
                           "incremental", self.classify)
        self.assertEqual(outcome, "historical")
        self.classify.assert_called_once()
        self.repository.expire_current.assert_not_called()
        self.assertFalse(self.repository.insert_risk.call_args.kwargs["current"])

    def test_historical_delete_preserves_current_assessment(self):
        self.item["action"] = "DELETE"
        self.repository.find_source_version.return_value = {**self.source, "id": 204, "version_no": 1}
        self.repository.find_current_risk.return_value = {"version_no": 2}
        self.assertEqual(_process(self.connection, self.repository, self.item,
                                  "incremental", self.classify), "deleted")
        self.repository.expire_current.assert_not_called()
        self.classify.assert_not_called()

    def test_matching_historical_result_skips_insertion(self):
        self.repository.find_source_version.return_value = {**self.source, "id": 204, "version_no": 1}
        self.repository.has_assessment.return_value = True
        self.assertEqual(_process(self.connection, self.repository, self.item,
                                  "incremental", self.classify), "skipped")
        self.repository.insert_risk.assert_not_called()

    def test_mismatched_source_fails_instead_of_classifying_other_subject(self):
        self.repository.find_source_version.return_value = {**self.source, "subject_id": "other"}
        with self.assertRaises(LookupError):
            _process(self.connection, self.repository, self.item, "incremental", self.classify)
        self.classify.assert_not_called()

    def test_reprocess_mode_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "initial or incremental"):
            run("watchlist", self.repository, 802156604, mode="reprocess")

    def test_missing_risk_category_preserves_existing_assessment(self):
        with self.assertRaisesRegex(ValueError, "Normalize legacy records"):
            _process(self.connection, self.repository, self.item,
                     "incremental", self.classify, subject="watchlist")
        self.classify.assert_not_called()
        self.repository.expire_current.assert_not_called()
        self.repository.insert_risk.assert_not_called()

    def test_current_and_historical_empty_risk_category(self):
        self.source["payload"]["RiskCategory"] = {"Labels": []}
        for historical in (False, True):
            with self.subTest(historical=historical):
                self.repository.reset_mock()
                self.repository.find_source_version.return_value = (
                    {**self.source, "id": 204} if historical else self.source
                )
                self.item["source_record_id"] = 204 if historical else 205
                self.assertEqual(
                    _process(self.connection, self.repository, self.item,
                             "incremental", self.classify, subject="watchlist"),
                    "skipped",
                )
                self.assertEqual(self.repository.expire_current.call_count, int(not historical))
                self.repository.insert_risk.assert_not_called()
        self.classify.assert_not_called()

    def test_risk_model_flag_controls_inference(self):
        for enabled, labels in (
            (True, []),
            (False, [{"Type": "List", "Value": "Sanctions"}]),
        ):
            with self.subTest(enabled=enabled):
                payload = {"RiskCategory": {"RiskModelEnabled": enabled, "Labels": labels}}
                self.source["payload"] = payload
                self.classify.reset_mock()
                self.assertEqual(
                    _process(self.connection, self.repository, self.item,
                             "incremental", self.classify, subject="watchlist"),
                    "versioned",
                )
                self.classify.assert_called_once_with(payload, run_model=enabled, dataset_code="EXAMPLE_LIST")

    def test_shared_list_does_not_apply_person_label_to_organization_subject(self):
        sources = [{"ListName": "DBM_PH_GOVERNMENT_OFFICIALS_DIRECTORY"}]
        person = {"EntityType": "Individual", "Sources": sources,
                  "RiskCategory": {"RiskModelEnabled": False, "Labels": [{"Type": "List", "Value": "PEP"}]}}
        office = {"EntityType": "Entity", "Sources": sources,
                  "RiskCategory": {"RiskModelEnabled": False, "Labels": []}}
        self.source["payload"] = person
        self.assertEqual(_process(self.connection, self.repository, self.item,
                                  "incremental", self.classify, subject="watchlist"), "versioned")
        self.classify.assert_called_once_with(person, run_model=False, dataset_code="EXAMPLE_LIST")
        self.classify.reset_mock()
        self.repository.reset_mock()
        self.item = {**self.item, "subject_id": "office-1", "source_record_id": 206}
        self.repository.find_source_version.return_value = {
            **self.source, "id": 206, "subject_id": "office-1", "payload": office,
        }
        self.repository.find_current_source.return_value = self.repository.find_source_version.return_value
        self.assertEqual(_process(self.connection, self.repository, self.item,
                                  "incremental", self.classify, subject="watchlist"), "skipped")
        self.classify.assert_not_called()
        self.repository.insert_risk.assert_not_called()
        self.repository.expire_current.assert_called_once_with(self.cursor, "office-1")


class DatasetCodeScopeTests(unittest.TestCase):
    def setUp(self):
        from contextlib import nullcontext

        self.connection = MagicMock()
        self.cursor = self.connection.cursor.return_value.__enter__.return_value
        self.repository = MagicMock()
        day = {key: 0 for key in (
            "processed_count", "versioned_count", "historical_count", "skipped_count",
            "deleted_count", "failed_count",
        )}
        day["limit_reached"] = False
        patches = {
            "advisory_job_lock": MagicMock(return_value=nullcontext(True)),
            "connection_pool": MagicMock(),
            "_scan": MagicMock(return_value=day),
        }
        for name, value in patches.items():
            patcher = patch(f"services.risk.processing.{name}", value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.pool = patches["connection_pool"]
        self.pool.getconn.return_value = self.connection
        self.scan = patches["_scan"]
        state = patch("services.risk.processing.jobStateRepository.load_state", return_value={})
        state.start()
        self.addCleanup(state.stop)

    def test_initial_scope_uses_code_lookup_and_database_dataset_id(self):
        for subject, code, dataset_id in (
            ("watchlist", "OFAC_SDN", 42),
            ("media", "BUSINESSWORLD_NEWS", 84),
        ):
            with self.subTest(subject=subject):
                self.cursor.reset_mock()
                self.scan.reset_mock()
                self.cursor.fetchall.return_value = [(dataset_id, 7)]
                result = run(subject, self.repository, 1, mode="initial", dataset_code=code)
                self.assertEqual(result["run_status"], "SUCCESS")
                query, params = self.cursor.execute.call_args.args
                self.assertIn("WHERE code = %s", query)
                self.assertEqual(params, (code,))
                self.assertEqual(self.scan.call_args.args[5], dataset_id)
                self.pool.putconn.assert_called_with(self.connection)

    def test_initial_scan_passes_dataset_id_to_record_query(self):


        self.repository.find_scan_end.return_value = 10
        self.repository.find_current_batch.return_value = []
        _scan(self.connection, self.repository, "watchlist", "initial", None, 42,
              100, None, MagicMock())
        self.repository.find_current_batch.assert_called_once_with(self.connection, 0, 10, 100, 42)
    def test_missing_or_duplicate_code_stops_before_scan(self):
        for subject in ("watchlist", "media"):
            for rows in ([], [(1, 7), (2, 8)]):
                with self.subTest(subject=subject, rows=rows):
                    self.scan.reset_mock()
                    self.cursor.fetchall.return_value = rows
                    with self.assertRaises(ValueError):
                        run(subject, self.repository, 1, mode="initial", dataset_code="BAD_CODE")
                    self.scan.assert_not_called()
                    self.pool.putconn.assert_called_with(self.connection)

    def test_blank_code_and_incremental_dataset_scope_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "must not be blank"):
            run("watchlist", self.repository, 1, mode="initial", dataset_code="   ")
        with self.assertRaisesRegex(ValueError, "omit dataset_code"):
            run("watchlist", self.repository, 1, mode="incremental", dataset_code="OFAC_SDN")
        self.pool.getconn.assert_not_called()

if __name__ == "__main__":
    unittest.main()
