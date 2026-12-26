"""Verify DBP records against the configured workbook normalization rules."""

from copy import deepcopy

import pytest

from pipelines.watchlistConfigs import WATCHLIST_CONFIGS
from services.watchlistPipeline.watchlistNormalizationService import (
    create_normalization_engines,
    normalize_record,
)
from transforms.preProcessingEngine import PreProcessingEngine


pytestmark = pytest.mark.unit
DATASET = "DBP_ASSOCIATED_INDIVIDUALS"
CONFIG = WATCHLIST_CONFIGS[DATASET]


@pytest.fixture(scope="module")
def engines():
    return create_normalization_engines(CONFIG, DATASET)


def normalize(raw, engines):
    prepared, = PreProcessingEngine().preprocess([deepcopy(raw)], CONFIG["preprocessing"])
    return normalize_record(prepared, *engines, DATASET)


def occupation_fields(record):
    fields = ("OccupationTitle", "Organization", "Department", "Note")
    return [{field: occupation[field] for field in fields} for occupation in record["Occupations"]]


def test_board_and_management_with_profile(engines):
    raw = {
        "list": {
            "directory_name": "Example Person,",
            "directory_position": ", President and Chief Executive Officer",
            "directory_section": "Board of Directors",
            "board_position_raw": ", President and Chief Executive Officer",
            "management_position_raw": ", President & Chief Executive Officer",
        },
        "detail": {
            "profile_title": "DBP President and CEO",
            "biography": "Example profile biography.",
            "image_urls": ["https://example.org/person.jpg"],
        },
        "detail_url": "https://example.org/person/",
    }
    result = normalize(raw, engines)

    assert result["EntityType"] == "Individual"
    assert result["Names"][0]["Name"] == "Example Person"
    assert occupation_fields(result) == [
        {"OccupationTitle": "DBP President and CEO", "Organization": "Development Bank of the Philippines",
         "Department": "Board of Directors", "Note": "President and Chief Executive Officer"},
        {"OccupationTitle": "DBP President and CEO", "Organization": "Development Bank of the Philippines",
         "Department": "Management", "Note": "President & Chief Executive Officer"},
    ]
    assert [(c["CountryType"], c["CountryCode"], c["CountryName"]) for c in result["Countries"]] == [
        ("Jurisdiction", "PH", "Philippines")
    ]
    assert result["Comments"] == [{"Type": "Biography", "Text": "Example profile biography."}]
    assert result["Attachments"] == [
        {"Type": "Photograph", "URL": "https://example.org/person.jpg"},
        {"Type": "Profile", "URL": "https://example.org/person/"},
    ]
    source, = result["Sources"]
    assert source["SourceType"] == "Official"
    assert source["DatasetCategory"] == ["SOE Associated Individuals"]
    assert source["SourceRecordId"] == result["EntityId"]


@pytest.mark.parametrize("section,board,management", [
    ("Board of Directors", ", Board position", None),
    ("Management", None, ", Management position"),
])
def test_single_directory_entry_without_profile(engines, section, board, management):
    position = board or management
    raw = {"list": {"directory_name": "Directory Person,", "directory_position": position,
                    "directory_section": section, "board_position_raw": board,
                    "management_position_raw": management}, "detail": {}}
    result = normalize(raw, engines)
    title = position.lstrip(", ")
    assert occupation_fields(result) == [{
        "OccupationTitle": title, "Organization": "Development Bank of the Philippines",
        "Department": section, "Note": title,
    }]
    assert result["Comments"] == []
    assert result["Attachments"] == []
    assert result["Countries"][0]["CountryType"] == "Jurisdiction"
    assert result["Countries"][0]["CountryCode"] == "PH"


def test_source_id_is_stable_when_profile_changes(engines):
    raw = {"list": {"directory_name": "Stable Person", "directory_position": "Director",
                    "board_position_raw": "Director", "management_position_raw": None},
           "detail": {}}
    first = normalize(raw, engines)
    raw["detail"] = {"profile_title": "Director", "biography": "Updated biography."}
    second = normalize(raw, engines)
    assert first["EntityId"]
    assert first["EntityId"] == second["EntityId"]
    assert second["Sources"][0]["SourceRecordId"] == second["EntityId"]
