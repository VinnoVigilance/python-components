"""
Golden (expected-value) tests for each source list.

Unlike test_source_conformance.py -- which checks only the *shape* of the output
so it survives routine mapping edits -- this file pins the handful of Sources[]
fields that are CONSTANT for a whole list: SourceType, DatasetCategory, ListName
and SourceName. Those are produced by `constant` handlers in mapping.xlsx, so
they never vary record-to-record and should change only when you deliberately
re-map a list.

This is the check that catches a *wrong value* in a new list's mapping -- e.g.
tagging a sanctions list with DatasetCategory "Crime", or pointing SourceName at
the wrong constant -- which the shape-only conformance test cannot see.

Onboarding a new list (the template):
  1. Drop its ~50-record sample at test/fixtures/sources/<LIST>_raw_sample.jsonl
  2. Add a line to SAMPLES below.
  3. Add the expected constants to GOLDEN below. Look them up in mapping.xlsx:
     the Sources[].SourceType / .DatasetCategory rows,
     under that list's column.
  Then run:  pytest test/unit/pipeline/test_source_golden.py -k <LIST>
"""

import json
from functools import lru_cache
from pathlib import Path

import pytest

from pipelines.watchlistConfigs import WATCHLIST_CONFIGS
from services.watchlistPipeline import watchlistNormalizationService as norm

pytestmark = pytest.mark.unit

FIXTURES = Path(__file__).resolve().parents[3] / "fixtures" / "sources"

# dataset_code -> committed sample file (mirrors test_source_conformance.SAMPLES).
SAMPLES = {
    "PNP_MOST_WANTED_WITH_REWARDS_CRIMINALITY_2022": "PNP_MOST_WANTED_WITH_REWARDS_CRIMINALITY_2022_raw_sample.jsonl",
    "HKPF_WANTED_PERSONS_NATIONAL_SECURITY": "HKPF_WANTED_PERSONS_NATIONAL_SECURITY_raw_sample.jsonl",
    "HKPF_WANTED_PERSONS_WITH_REWARD_NOTICES": "HKPF_WANTED_PERSONS_WITH_REWARD_NOTICES_raw_sample.jsonl",
    "BSP_SENIOR_OFFICIALS": "BSP_SENIOR_OFFICIALS_raw_sample.jsonl",
    "OFAC_SDN": "OFAC-SDN_raw_sample.jsonl",
    "OFAC_NON_SDN": "OFAC-NON-SDN_raw_sample.jsonl",
    "UKSL": "UKSL_raw_sample.jsonl",
    "DFAT": "DFAT_raw_sample.jsonl",
    "EU_DESIGNATED_VESSELS": "EU-DESIGNATED-VESSELS_raw_sample.jsonl",
    "EU_TRAVEL_BAN": "EU-TRAVEL-BAN_raw_sample.jsonl",
    "EU_FINANCIAL_SANCTIONS": "EU-FINANCIAL-SANCTIONS_raw_sample.jsonl",
    "UN_SANCTIONS": "UN-SANCTIONS_raw_sample.jsonl",
    "ATC_DESIGNATED_TERRORIST_INDIVIDUALS": "ATC-DESIGNATED-TERRORIST-INDIVIDUALS_raw_sample.jsonl",
    "ATC_DESIGNATED_TERRORIST_GROUPS": "ATC-DESIGNATED-TERRORIST-GROUPS_raw_sample.jsonl",
    "DNFBP": "DNFBP_raw_sample.jsonl",
    "FBI_WANTED": "FBI-WANTED_raw_sample.jsonl",
    "DMW_RECRUITMENT_AGENCIES": "DMW-RECRUITMENT-AGENCIES_raw_sample.jsonl",
    "INTERPOL_RED_NOTICES": "INTERPOL-RED-NOTICES_raw_sample.jsonl",
    "INTERPOL_UNSC_SPECIAL_NOTICES": "INTERPOL_UNSC_SPECIAL_NOTICES_raw_sample.jsonl",
    "GPPB_BLACKLISTED_ENTITIES": "GPPB-BLACKLISTED-ENTITIES_raw_sample.jsonl",
    "COMELEC_2025_SENATORS": "COMELEC-2025-SENATORS_raw_sample.jsonl",
    "DILG_LOCAL_OFFICIALS": "DILG-LOCAL-OFFICIALS_raw_sample.jsonl",
    "SECO_SANCTIONS": "SECO-SANCTIONS_raw_sample.jsonl",
    "CFTC_RED_LIST": "CFTC-RED-LIST_raw_sample.jsonl",
    "US_MARSHALS_PROFILED_FUGITIVES": "US-MARSHALS-PROFILED-FUGITIVES_raw_sample.jsonl",
    "US_STATE_TERRORIST_EXCLUSION": "US-STATE-TERRORIST-EXCLUSION_raw_sample.jsonl",
    "EU_MOST_WANTED": "EU-MOST-WANTED_raw_sample.jsonl",
    "WORLD_BANK_OTHER_SANCTIONS": "WORLD-BANK-OTHER-SANCTIONS_raw_sample.jsonl",
    "PH_HOUSE_MEMBERS": "PH-HOUSE-MEMBERS_raw_sample.jsonl",
    "CIA_WORLD_LEADERS_HISTORICAL": "CIA-WORLD-LEADERS-HISTORICAL_raw_sample.jsonl",
    "ADB_DEBARMENT_SUSPENSION": "ADB-DEBARMENT-SUSPENSION_raw_sample.jsonl",
    "AFDB_DEBARRED_ENTITIES": "AFDB-DEBARRED-ENTITIES_raw_sample.jsonl",
    "CANADA_CONSOLIDATED_SANCTIONS": "CANADA_CONSOLIDATED_SANCTIONS_raw_sample.jsonl",
    "EBRD_INELIGIBLE_ENTITIES": "EBRD_INELIGIBLE_ENTITIES_raw_sample.jsonl",
    "PNP_PRO9_MOST_WANTED_2024": "PNP_PRO9_MOST_WANTED_2024_raw_sample.jsonl",
    "LANDBANK_BOARD_OF_DIRECTORS_AND_MANAGEMENT_TEAM": "LANDBANK_BOARD_OF_DIRECTORS_AND_MANAGEMENT_TEAM_raw_sample.jsonl",
    "SSS_MANAGEMENT_DIRECTORY": "SSS_MANAGEMENT_DIRECTORY_raw_sample.jsonl",
    "GSIS_MANAGEMENT_DIRECTORY": "GSIS_MANAGEMENT_DIRECTORY_raw_sample.jsonl",
    "PHILHEALTH_BOARD_OF_DIRECTORS": "PHILHEALTH_BOARD_OF_DIRECTORS_raw_sample.jsonl",
}

# dataset_code -> the constant Sources[] fields every record of that list must carry.
# These are the human-blessed expected values; they must match the `constant`
# handlers in mapping.xlsx exactly -- sanctions lists -> "Sanctions",
# DNFBP -> "Regulatory".
#
# DatasetCategory may be a SET when a list is inherently more than one thing:
# A set expects the values spread across Sources[] entries; a plain string
# expects that single value on every entry.
GOLDEN = {
    "PNP_MOST_WANTED_WITH_REWARDS_CRIMINALITY_2022": {
        "SourceType": "Official", "DatasetCategory": "Law Enforcement",
    },
    "HKPF_WANTED_PERSONS_NATIONAL_SECURITY": {
        "SourceType": "Official", "DatasetCategory": "Law Enforcement",
    },
    "HKPF_WANTED_PERSONS_WITH_REWARD_NOTICES": {
        "SourceType": "Official", "DatasetCategory": "Law Enforcement",
    },
    "BSP_SENIOR_OFFICIALS": {
        "SourceType": "Official", "DatasetCategory": "PEP",
    },
    "LANDBANK_BOARD_OF_DIRECTORS_AND_MANAGEMENT_TEAM": {
        "SourceType": "Official", "DatasetCategory": "SOE Associated Individuals",
    },
    "INTERPOL_UNSC_SPECIAL_NOTICES": {
        "SourceType": "Official", "DatasetCategory": "Sanctions",
    },
    "OFAC_SDN": {
        "SourceType": "Official", "DatasetCategory": "Sanctions",
    },
    "OFAC_NON_SDN": {
        "SourceType": "Official", "DatasetCategory": "Sanctions",
    },
    "UKSL": {
        "SourceType": "Official", "DatasetCategory": "Sanctions",
    },
    "DFAT": {
        "SourceType": "Official", "DatasetCategory": "Sanctions",
    },
    "EU_DESIGNATED_VESSELS": {
        "SourceType": "Official", "DatasetCategory": "Sanctions",
    },
    "EU_TRAVEL_BAN": {
        "SourceType": "Official", "DatasetCategory": "Sanctions",
    },
    "EU_FINANCIAL_SANCTIONS": {
        "SourceType": "Official", "DatasetCategory": "Sanctions",
    },
    "UN_SANCTIONS": {
        "SourceType": "Official", "DatasetCategory": "Sanctions",
    },
    "ATC_DESIGNATED_TERRORIST_INDIVIDUALS": {
        "SourceType": "Official", "DatasetCategory": "Sanctions",
    },
    "ATC_DESIGNATED_TERRORIST_GROUPS": {
        "SourceType": "Official", "DatasetCategory": "Sanctions",
    },
    "DNFBP": {
        "SourceType": "Official", "DatasetCategory": "Regulatory",
    },
    "FBI_WANTED": {
        "SourceType": "Official", "DatasetCategory": "Law Enforcement",
    },
    "DMW_RECRUITMENT_AGENCIES": {
        "SourceType": "Official", "DatasetCategory": "Regulatory",
    },
    "INTERPOL_RED_NOTICES": {
        "SourceType": "Official", "DatasetCategory": "Law Enforcement",
    },
    "GPPB_BLACKLISTED_ENTITIES": {
        "SourceType": "Official", "DatasetCategory": "Regulatory",
    },
    "COMELEC_2025_SENATORS": {
        "SourceType": "Official", "DatasetCategory": "PEP",
    },
    "DILG_LOCAL_OFFICIALS": {
        "SourceType": "Official", "DatasetCategory": "PEP",
    },
    "SECO_SANCTIONS": {
        "SourceType": "Official", "DatasetCategory": "Sanctions",
    },
    "CFTC_RED_LIST": {
        "SourceType": "Official", "DatasetCategory": "Regulatory",
    },
    "US_MARSHALS_PROFILED_FUGITIVES": {
        "SourceType": "Official", "DatasetCategory": "Law Enforcement",
    },
    "US_STATE_TERRORIST_EXCLUSION": {
        "SourceType": "Official", "DatasetCategory": "Sanctions",
    },
    "EU_MOST_WANTED": {
        "SourceType": "Official", "DatasetCategory": "Law Enforcement",
    },
    "WORLD_BANK_OTHER_SANCTIONS": {
        "SourceType": "Official", "DatasetCategory": "Sanctions",
    },
    "PH_HOUSE_MEMBERS": {
        "SourceType": "Official", "DatasetCategory": "PEP",
    },
    "CIA_WORLD_LEADERS_HISTORICAL": {
        "SourceType": "Official", "DatasetCategory": "PEP",
    },
    "ADB_DEBARMENT_SUSPENSION": {
        "SourceType": "Official", "DatasetCategory": "Sanctions",
    },
    "AFDB_DEBARRED_ENTITIES": {
        "SourceType": "Official", "DatasetCategory": "Sanctions",
    },
    "CANADA_CONSOLIDATED_SANCTIONS": {
        "SourceType": "Official", "DatasetCategory": "Sanctions",
    },
    "EBRD_INELIGIBLE_ENTITIES": {
        "SourceType": "Official", "DatasetCategory": "Regulatory",
    },
    "PNP_PRO9_MOST_WANTED_2024": {
        "SourceType": "Official", "DatasetCategory": "Law Enforcement",
    },
    "LANDBANK_BOARD_OF_DIRECTORS_AND_MANAGEMENT_TEAM": {
        "SourceType": "Official", "DatasetCategory": "SOE Associated Individuals",
    },
    "SSS_MANAGEMENT_DIRECTORY": {
        "SourceType": "Official", "DatasetCategory": "SOE Associated Individuals",
    },
    "GSIS_MANAGEMENT_DIRECTORY": {
        "SourceType": "Official", "DatasetCategory": "SOE Associated Individuals",
    },
    "PHILHEALTH_BOARD_OF_DIRECTORS": {
        "SourceType": "Official", "DatasetCategory": "SOE Associated Individuals",
    },
}


@lru_cache(maxsize=None)
def _canonical_records(dataset_code):
    """Run the real normalization chain over the list's committed sample."""
    config = WATCHLIST_CONFIGS[dataset_code]
    pre, mapper, post = norm.create_normalization_engines(config, dataset_code)

    with open(FIXTURES / SAMPLES[dataset_code], encoding="utf-8") as f:
        raw_records = [json.loads(line) for line in f if line.strip()]

    return tuple(
        norm.normalize_record(r, pre, mapper, post, dataset_code) for r in raw_records
    )


def test_samples_and_golden_cover_the_same_lists():
    """Guard: a list can never be added to one table but forgotten in the other,
    which would silently skip its golden check."""
    assert set(SAMPLES) == set(GOLDEN), (
        f"SAMPLES vs GOLDEN mismatch: "
        f"only in SAMPLES={sorted(set(SAMPLES) - set(GOLDEN))}, "
        f"only in GOLDEN={sorted(set(GOLDEN) - set(SAMPLES))}"
    )


@pytest.mark.parametrize("dataset_code", list(GOLDEN))
class TestSourceGolden:

    def test_sources_constants_match_expected(self, dataset_code):
        expected = dict(GOLDEN[dataset_code])
        dataset_expected = expected.pop("DatasetCategory")
        records = _canonical_records(dataset_code)
        assert records, f"{dataset_code}: no sample records loaded"

        saw_sources = False
        for rec in records:
            sources = rec.get("Sources") or []
            for src in sources:
                saw_sources = True
                for field, want in expected.items():
                    got = src.get(field)
                    assert got == want, (
                        f"{dataset_code}: Sources[].{field} = {got!r}, expected "
                        f"{want!r} -- check the Sources[].{field} row under the "
                        f"'{dataset_code}' column in mapping.xlsx"
                    )

            if not sources:
                continue

            expected_categories = (set(dataset_expected) if isinstance(dataset_expected, (set, frozenset))
                                   else {dataset_expected})
            for src in sources:
                got = src.get("DatasetCategory")
                assert isinstance(got, list) and set(got) == expected_categories, (
                    f"{dataset_code}: Sources[].DatasetCategory = {got!r}, "
                    f"expected {expected_categories!r}"
                )

        assert saw_sources, (
            f"{dataset_code}: no Sources[] entry was produced for any sample record "
            f"-- the mapping's 'sources' group did not populate"
        )


def test_pnp_pro9_2024_card_fields_survive_normalization():
    records = _canonical_records("PNP_PRO9_MOST_WANTED_2024")
    assert len(records) == 34
    assert len({record["EntityId"] for record in records}) == 34
    assert all(record["EntityType"] == "Individual" for record in records)
    assert all(record["Sources"][0]["SourceURL"].endswith(
        "/02-TMWP-PROVINCIAL-LEVEL.pdf"
    ) for record in records)

    by_name = {record["Names"][0]["Name"]: record for record in records}
    antung = by_name["ANTUNG HASAN ASNALUL"]
    assert {item["Type"]: item["Value"] for item in antung["additionalInfo"]} == {
        "Offense": "MURDER",
        "Case Reference": "32819",
        "Crime Activity": (
            "Laying of IED, Ambuscade, Illegal Drug Trade, "
            "Extortion, Gun-for-Hire"
        ),
        "Issuing Unit": "ZCPO",
        "List Level": "CITY",
        "List Reference Year": "2024",
    }
    assert sum(
        any(item["Type"] == "Crime Activity" for item in record["additionalInfo"])
        for record in records
    ) == 1
