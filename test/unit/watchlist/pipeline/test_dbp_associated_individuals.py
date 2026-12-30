"""Verify DBP records against the configured workbook normalization rules."""

from copy import deepcopy
from pathlib import Path
from unittest.mock import MagicMock

import pytest
import yaml
from scrapy import Request
from scrapy.http import HtmlResponse

from ingestion.crawler.models import CrawlerTask
from ingestion.crawler.spiders.savedHtmlSpider import SavedHtmlSpider
from pipelines.watchlistConfigs import WATCHLIST_CONFIGS
from services.watchlistPipeline.watchlistNormalizationService import (
    create_normalization_engines,
    normalize_record,
)
from transforms.preProcessingEngine import PreProcessingEngine


pytestmark = pytest.mark.unit
DATASET = "DBP_ASSOCIATED_INDIVIDUALS"
CONFIG = WATCHLIST_CONFIGS[DATASET]
ROOT = Path(__file__).resolve().parents[4]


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
            "name_section_id": "Example Person|Board of Directors",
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
                    "directory_section": section, "name_section_id": f"Directory Person|{section}",
                    "board_position_raw": board,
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
                    "name_section_id": "Stable Person|Board of Directors",
                    "board_position_raw": "Director", "management_position_raw": None},
           "detail": {}}
    first = normalize(raw, engines)
    raw["detail"] = {"profile_title": "Director", "biography": "Updated biography."}
    second = normalize(raw, engines)
    assert first["EntityId"]
    assert first["EntityId"] == second["EntityId"]
    assert second["Sources"][0]["SourceRecordId"] == second["EntityId"]


def test_directory_preserves_24_entries_and_shared_profile(engines):
    # This fixture mirrors the inspected directory's structure, including
    # differently nested links, names with commas, and four unlinked people.
    board = [
        ("Philip G. Lo", "Chairman", "pglo"),
        ("Michael O. de Jesus", "President and Chief Executive Officer", "mdejesus"),
        ("Emmeline C. David", "Director", "ecdavid"),
        ("Eddie Abel C. Dorotan", "Director", "eacdorotan"),
        ("Delfin T. Hallare, Jr.", "Director", "dthallare"),
        ("Cesar M. Jayme, Jr.", "Director", "cmjaymejr"),
        ("Jaime Z. Paz", "Director", "jzpaz"),
        ("Armando O. Raquel-Santos", "Director", "aors"),
        ("Eduardo F. Saguil", "Director", "efsaguil"),
    ]
    management = [
        ("Michael O. de Jesus", "President &amp; Chief Executive Officer", "mdejesus"),
        ("Catherine T. Magana", "Operations Sector", "cmagana"),
        ("Carel D. Halog", "Treasury &amp; Corporate Finance Sector", "cdhalog"),
        ("Romeo B. Carandang", "Branch Banking Sector", "rcarandang"),
        ("Soraya F. Adiong", "Development and Resiliency Sector", "adiong"),
        ("Ronaldo U. Tepora", "Corporate Services Sector", "rtepora"),
        ("Daniel M. Gonzales", "Development Lending Sector", None),
        ("Wilfimell S. Tolentino-Macaraeg", "Human Resources Management Group", None),
        ("Ivan Philippe G. Ibero", "Legal Services Group", "ipgibero"),
        ("Jose M. De Vera", "Information and Communications Technology Sector", "jmdevera"),
        ("Rodrigo Jesus V. Mantaring", "Strategic Planning Group", "rjvmantaring"),
        ("Jeshryl D. Aranzaso", "Enterprise Risk Management Group", None),
        ("Micaela V. Masigan", "Office of the President and CEO", "mvmarasigan"),
        ("Patrick Brian L. Tan", "Compliance Management Group", None),
        ("Zandro Carlos P. Sison", "Corporate Affairs Department", "zcpsison"),
    ]

    def row(name, position, slug, nested):
        if not slug:
            return f"<strong>{name},</strong> {position}<br>\n"
        url = f"{CONFIG['url']}{slug}/"
        if nested:
            return f'<strong><a href="{url}">{name}</a>,</strong> {position}<br>\n'
        return f'<a href="{url}"><strong>{name}</strong></a>, {position}<br>\n'

    board_html = "".join(row(*item, False) for item in board)
    management_html = "".join(row(*item, i % 2 == 1) for i, item in enumerate(management))
    html = ("<article><div class='entry-content'>"
            "<div><div id='board-of-directors'><h2>Board of Directors</h2></div></div>"
            f"<p>{board_html}</p>"
            f"<div><div id='management'><h2>Management</h2><p>{management_html}</p></div></div>"
            "</div></article>")

    config = yaml.safe_load((ROOT / CONFIG["source_config"]).read_text(encoding="utf-8"))
    config["storage"]["save_detail_pages"] = False
    spider = SavedHtmlSpider(
        task=CrawlerTask(url=CONFIG["url"], dataset_code=DATASET),
        crawler_config=config, storage=MagicMock(), records=[], expected_details=[],
    )
    response = HtmlResponse(url=CONFIG["url"], body=html.encode(), encoding="utf-8")
    discovered = list(spider.parse(response))
    requests = [item for item in discovered if isinstance(item, Request)]
    list_only = [item for item in discovered if isinstance(item, dict)]
    assert len(requests) == 20
    assert len(list_only) == 4
    michael_requests = [request for request in requests if request.url.endswith('/mdejesus/')]
    assert len(michael_requests) == 2
    assert all(request.dont_filter for request in michael_requests)
    assert len({request.cb_kwargs['record_id'] for request in michael_requests}) == 2

    records = list(list_only)
    for request in requests:
        name = request.cb_kwargs['list_data']['directory_name'].rstrip(',')
        profile = (f"<article><div class='entry-content'><p><strong>{name}</strong>"
                   "DBP President and CEO</p><p>Example profile biography.</p>"
                   "<img src='https://example.org/person.jpg'></div></article>")
        detail = HtmlResponse(url=request.url, body=profile.encode(), encoding="utf-8", request=request)
        records.extend(request.callback(detail, **request.cb_kwargs))

    assert len(records) == 24
    prepared = PreProcessingEngine().preprocess(records, CONFIG["preprocessing"])
    results = [normalize_record(record, *engines, DATASET) for record in prepared]
    assert len({record['EntityId'] for record in results}) == 24
    michael = [record for record in results if record['Names'][0]['Name'] == 'Michael O. de Jesus']
    assert len(michael) == 2
    assert len({record['EntityId'] for record in michael}) == 2
    assert {record['Occupations'][0]['Department'] for record in michael} == {
        'Board of Directors', 'Management',
    }
    assert {record['Occupations'][0]['Note'] for record in michael} == {
        'President and Chief Executive Officer', 'President & Chief Executive Officer',
    }
    for record in michael:
        assert len(record['Occupations']) == 1
        assert record['Comments'] == [{'Type': 'Biography', 'Text': 'Example profile biography.'}]
        assert any(attachment['URL'].endswith('/mdejesus/') for attachment in record['Attachments'])
