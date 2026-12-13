from pathlib import Path

import pytest
import yaml

from services.adverseMediaPipeline.mediaNormalizationService import MediaNormalizationService


pytestmark = pytest.mark.unit
ROOT = Path(__file__).resolve().parents[4]
DATASET = "SEC_US_ADMINISTRATIVE_PROCEEDINGS"


@pytest.fixture(scope="module")
def configuration():
    with (ROOT / "config/mediaSources.yaml").open(encoding="utf-8") as stream:
        return yaml.safe_load(stream)


def test_sec_uses_daily_direct_crawler_and_existing_recovery(configuration):
    source = configuration["sources"][DATASET]
    assert source["enabled"] is True
    assert source["schedule"] == "daily"
    assert source["acquisition"]["type"] == "crawler"
    assert source["acquisition"]["fetch_strategy"] == "direct"
    settings = source["acquisition"]["crawler_settings"]
    assert settings["retry_times"] == 3
    assert settings["user_agent_env"] == "SEC_HTTP_USER_AGENT"
    assert source["discovery"]["start_page"] == 0
    pagination = source["discovery"]["pagination"]
    assert pagination["url_pattern"] == source["url"] + "?page={page}"
    assert pagination["max_consecutive_failures"] == 5
    assert pagination["empty_selector"] and pagination["empty_pattern"]
    assert source["discovery_by_mode"]["INITIAL"] == {"policy": "full_scan"}
    assert source["discovery_by_mode"]["INCREMENTAL"] == {
        "policy": "stop_after_known", "threshold": 5,
    }
    documents = source["document_download"]
    assert documents["url_fields"] == ["PublicationURL"]
    assert documents["transport"] == "http"
    assert documents["parsers"]["pdf"]["ocr_empty_pages"] is True


def test_crime_judicial_sources_are_disabled(configuration):
    sources = [source for source in configuration["sources"].values()
               if source.get("dataset_category") == "Crime / Judicial Records"]
    assert sources
    assert all(source["enabled"] is False for source in sources)


@pytest.mark.parametrize("extension", ["pdf", "txt"])
def test_sec_workbooks_preserve_metadata_and_expand_identifiers(configuration, extension):
    source = configuration["sources"][DATASET]
    publication = f"https://www.sec.gov/files/order.{extension}"
    related = "https://www.sec.gov/files/related.pdf"
    comments = "https://www.sec.gov/comments/3-20628"
    normalized = MediaNormalizationService(configuration["global"], source).normalize({
        "Title": "Example Order", "PublicationURL": publication, "SourceURL": source["url"],
        "DocumentBodyText": "Full primary document text", "date.originalValue": "2026-12-01",
        "ReleaseNumbers": ["34-106673; 34-107089"], "FileNumbers": ["3-20628, 3-20629"],
        "SeeAlsoURLs": [related], "SubmitCommentsURLs": [comments],
        "CommentsDueText": "30 days", "SubmitCommentsText": "Notice of proposed plan",
    })
    assert normalized["Content"]["BodyText"] == "Full primary document text"
    assert normalized["Content"]["Title"] == "Example Order"
    assert normalized["Sources"][0]["SourceType"] == "Official"
    assert normalized["Sources"][0]["DatasetCategory"] == "Regulatory"
    assert normalized["Sources"][0]["SourceRecordId"] == publication
    assert "Comments due: 30 days" in normalized["Sources"][0]["Note"]
    assert "Submit comments on: Notice of proposed plan" in normalized["Sources"][0]["Note"]
    assert normalized["Dates"][0]["FullDate"] == "2026-12-01"
    assert [item["Value"] for item in normalized["Identifiers"]] == [
        "34-106673", "34-107089", "3-20628", "3-20629",
    ]
    assert [item["URL"] for item in normalized["URLs"] if item["URLType"] == "Related"] == [
        related, comments,
    ]
    assert normalized["Attachments"] == [{"Type": "Document", "URL": publication}]
