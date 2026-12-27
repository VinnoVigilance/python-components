"""Regression tests for the PhilHealth board directory and PDF profiles."""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import yaml
from scrapy import Request
from scrapy.http import HtmlResponse, Response

from ingestion.crawler.models import CrawlerTask
from ingestion.crawler.spiders.savedHtmlSpider import SavedHtmlSpider
from pipelines.watchlistConfigs import WATCHLIST_CONFIGS
from services.watchlistPipeline.watchlistNormalizationService import (
    create_normalization_engines,
    normalize_record,
)
from transforms.preProcessingEngine import PreProcessingEngine


pytestmark = pytest.mark.unit
ROOT = Path(__file__).resolve().parents[4]
CODE = "PHILHEALTH_BOARD_OF_DIRECTORS"
CONFIG = WATCHLIST_CONFIGS[CODE]


def build_spider(tmp_path):
    source_config = yaml.safe_load(
        (ROOT / CONFIG["source_config"]).read_text(encoding="utf-8")
    )
    storage = MagicMock()
    stored_pdf = tmp_path / "profile.pdf"

    def save_detail_file(*, content, **_):
        stored_pdf.write_bytes(content)
        return str(stored_pdf)

    storage.save_detail_file.side_effect = save_detail_file
    return SavedHtmlSpider(
        task=CrawlerTask(url=CONFIG["url"], dataset_code=CODE),
        crawler_config=source_config,
        storage=storage,
        records=[],
        expected_details=[],
    )


def listing_html():
    return """
    <table class="bod">
      <thead><tr><th>Ex-Officio Members</th><th>Representative/Alternate</th></tr></thead>
      <tbody>
        <tr>
          <td><a href="bod/Jane_BiographicalSketch.pdf">JANE A. DOE</a><br>
            Secretary, Department of Health<br><!-- CMS comment -->
            Assumed on May 06, 2024 - Present Age: 48<br></td>
          <td><a href="#">JOHN B. ROE</a><br>
            Alternate Member, Department of Health<br></td>
        </tr>
        <tr><td colspan="2"><strong>Appointive Members</strong></td></tr>
        <tr><td><a href="">MARY C. SMITH</a><br>
          Acting President and CEO<br></td><td>&nbsp;</td></tr>
        <tr><td colspan="2"><strong>Office of the Corporate Secretary</strong></td></tr>
        <tr><td><a href="#">ATTY. PAT D. LEE</a><br>
          Corporate Secretary<br></td><td>&nbsp;</td></tr>
      </tbody>
    </table>
    """


def test_listing_uses_each_person_anchor_and_preserves_sections(tmp_path):
    spider = build_spider(tmp_path)
    response = HtmlResponse(
        url=CONFIG["url"],
        body=listing_html().encode("utf-8"),
        encoding="utf-8",
    )

    results = list(spider.parse(response))
    requests = [item for item in results if isinstance(item, Request)]
    listing_records = [item for item in results if isinstance(item, dict)]

    assert len(requests) == 1
    assert len(listing_records) == 3
    assert requests[0].cb_kwargs["list_data"] == {
        "name": "JANE A. DOE",
        "profile_url": "https://www.philhealth.gov.ph/about_us/bod/Jane_BiographicalSketch.pdf",
        "position": "Secretary, Department of Health",
        "position_context": (
            "Secretary, Department of Health | "
            "Assumed on May 06, 2024 - Present Age: 48"
        ),
        "assumed_line": "Assumed on May 06, 2024 - Present Age: 48",
        "section": "Ex-Officio Members",
    }
    assert listing_records[0]["list"]["section"] == "Ex-Officio Members"
    assert listing_records[1]["list"]["section"] == "Appointive Members"
    assert listing_records[2]["list"]["section"] == "Office of the Corporate Secretary"


def test_pdf_detail_extracts_text_saves_document_and_keeps_raw_shape(tmp_path):
    spider = build_spider(tmp_path)
    response = HtmlResponse(
        url="https://www.philhealth.gov.ph/about_us/bod/Jane_BiographicalSketch.pdf",
        body=b"%PDF-1.7 fake profile",
        encoding="latin-1",
    )
    list_data = {
        "name": "JANE A. DOE",
        "profile_url": response.url,
        "position": "Secretary, Department of Health",
        "position_context": "Secretary, Department of Health",
        "assumed_line": "Assumed on May 06, 2024 - Present Age: 48",
        "section": "Ex-Officio Members",
    }

    with patch(
        "ingestion.crawler.spiders.savedHtmlSpider.PdfParser.parse",
        return_value=[{
            "BodyText": (
                "JANE A. DOE\nBoard Member\nAge: 48\n"
                "Jane A. Doe is a public servant."
            )
        }],
    ):
        record = next(
            spider.parse_pdf_detail(
                response=response,
                list_data=list_data,
                record_id="https://www.philhealth.gov.ph/about_us/bod/Jane_BiographicalSketch.pdf",
                detail_url=response.url,
            )
        )

    assert record["detail"]["profile_text"].startswith("JANE A. DOE")
    assert record["detail"]["pdf_age"] == "48"
    assert record["attachments"] == [{"type": "Document", "url": response.url}]
    assert Path(record["detail_file_path"]).suffix == ".pdf"
    assert Path(record["detail_file_path"]).is_file()


def test_pdf_directorship_section_is_extracted_as_multiple_values():
    source_config = yaml.safe_load(
        (ROOT / CONFIG["source_config"]).read_text(encoding="utf-8")
    )
    text = (
        "JANE A. DOE\n"
        "Age: 48\n"
        "Directorship in other GOCCs and PLCs:\n"
        "Member, Land Bank of the Philippines Board\n"
        "Chairperson, Social Security System Board\n"
        "Jane A. Doe is a public servant."
    )

    assert SavedHtmlSpider._extract_pdf_field(
        text,
        source_config["pdf_detail"]["fields"]["pdf_directorships"],
    ) == [
        "Land Bank of the Philippines Board",
        "Social Security System Board",
    ]


def test_preprocessing_builds_stable_source_id_and_position_date():
    raw = {
        "source_record_id": "old-pdf-url",
        "list": {
            "name": "JANE A. DOE",
            "section": "Ex-Officio Members",
            "position": "Secretary, Department of Health",
            "position_context": "Secretary, Department of Health",
            "assumed_line": "Assumed on May 06, 2024 - Present Age: 48",
        },
        "detail": {},
    }

    [prepared] = PreProcessingEngine().preprocess(
        [raw], CONFIG["preprocessing"]
    )

    assert prepared["entity_type"] == "Individual"
    assert prepared["source_record_id"].startswith("PHILHEALTH-BOARD-")
    assert prepared["assumed_day"] == "06"
    assert prepared["assumed_month"] == "May"
    assert prepared["assumed_year"] == "2024"
    assert prepared["age"] == "48"


def test_mapping_keeps_pdf_profile_and_structured_position_data():
    raw = {
        "source_record_id": "old-pdf-url",
        "list": {
            "name": "JANE A. DOE",
            "section": "Ex-Officio Members",
            "position": "Secretary, Department of Health",
            "position_context": (
                "Secretary, Department of Health | "
                "Assumed on May 06, 2024 - Present Age: 48"
            ),
            "assumed_line": "Assumed on May 06, 2024 - Present Age: 48",
        },
        "detail": {
            "profile_text": "JANE A. DOE\nOfficial profile biography.",
            "pdf_directorships": [
                "Land Bank of the Philippines Board",
                "Social Security System Governing Board",
            ],
        },
        "attachments": [{
            "type": "Document",
            "url": "https://example.test/jane-profile.pdf",
        }],
    }

    [prepared] = PreProcessingEngine().preprocess(
        [raw], CONFIG["preprocessing"]
    )
    engines = create_normalization_engines(CONFIG, CODE)
    result = normalize_record(prepared, *engines, dataset_code=CODE)

    assert result["EntityType"] == "Individual"
    assert result["Names"][0]["Name"] == "JANE A. DOE"
    assert result["Sources"][0]["ListName"] == CODE
    assert result["Sources"][0]["DatasetCategory"] == [
        "SOE Associated Individuals"
    ]
    assert all(
        "SourceRecordId" not in source
        for source in result["Sources"]
    )
    assert result["Occupations"][0]["Department"] == "Ex-Officio Members"
    assert result["Occupations"][0]["SinceMonth"] == "05"
    assert result["Dates"] == [{
        "OriginalValue": "Assumed on May 06, 2024 - Present Age: 48",
        "FullDate": "2024-05-06",
        "Day": "06",
        "Month": "05",
        "Year": "2024",
        "Type": "Position Start Date",
        "IsApproximate": "false",
        "Note": "",
    }]
    assert result["Comments"] == [{
        "Type": "Biography",
        "Text": "JANE A. DOE Official profile biography.",
    }]
    assert result["Relationships"] == [
        {
            "RelationType": "Director Of",
            "RelatedEntityID": "",
            "RelatedEntityName": "Land Bank of the Philippines Board",
            "StartDate": "",
            "EndDate": "",
            "Note": "",
        },
        {
            "RelationType": "Director Of",
            "RelatedEntityID": "",
            "RelatedEntityName": "Social Security System Governing Board",
            "StartDate": "",
            "EndDate": "",
            "Note": "",
        },
    ]
    assert result["additionalInfo"] == [{"Type": "Age", "Value": "48"}]
    assert result["Attachments"] == [{
        "Type": "Document",
        "URL": "https://example.test/jane-profile.pdf",
    }]
