"""Offline coverage for the GSIS management directory table source."""

from pathlib import Path
from unittest.mock import MagicMock

import pytest
import yaml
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
ROOT = Path(__file__).resolve().parents[4]
CODE = "GSIS_MANAGEMENT_DIRECTORY"
CONFIG = WATCHLIST_CONFIGS[CODE]


def _html():
    return """
    <table>
      <tr><td>Officer</td><td>Position</td><td>Contact Number/s</td></tr>
      <tr><td>Finance Sector</td><td></td><td></td></tr>
      <tr><td>Mario C. Angay</td><td>Executive<br>Vice President</td><td>7-976-4673</td></tr>
      <tr><td>Jose Arnulfo Veloso</td><td>President<br>and General Manager</td><td>**********</td></tr>
      <tr><td>Financial Management Group</td><td></td><td></td></tr>
      <tr><td>Mario C. Angay</td><td>Concurrent Senior Vice President</td><td>7-976-4673</td></tr>
      <tr></tr>
    </table>
    """


def _records(markup=None):
    crawler_config = yaml.safe_load(
        (ROOT / CONFIG["source_config"]).read_text(encoding="utf-8")
    )
    spider = SavedHtmlSpider(
        task=CrawlerTask(url=CONFIG["url"], dataset_code=CODE),
        crawler_config=crawler_config,
        storage=MagicMock(),
        records=[],
        expected_details=[],
    )
    response = HtmlResponse(
        url=CONFIG["url"],
        body=(_html() if markup is None else markup).encode("utf-8"),
        encoding="utf-8",
    )
    raw = list(spider.parse(response))
    prepared = PreProcessingEngine().preprocess(raw, CONFIG["preprocessing"])
    engines = create_normalization_engines(CONFIG, CODE)
    return raw, [normalize_record(row, *engines, dataset_code=CODE) for row in prepared]


def test_config_uses_cloudflare_bypass_and_safe_record_floor():
    assert CONFIG["download_method"] == "BYPASS"
    assert CONFIG["bypass_config"]["challenge"] == "cloudflare"
    assert CONFIG["bypass_config"]["navigation_mode"] == "safe_get"
    assert CONFIG["bypass_config"]["actions"][0]["type"] == "text"
    assert CONFIG["minimum_record_count"] == 40
    assert "min_size_bytes" not in CONFIG["bypass_config"]["validation"]


def test_table_assignments_with_same_name_stay_separate():
    raw, people = _records()

    assert [item["list"]["name"] for item in raw] == [
        "Mario C. Angay", "Jose Arnulfo Veloso", "Mario C. Angay"
    ]
    assert raw[0]["list"]["roles"][0]["position"] == "Executive Vice President"
    assert raw[2]["list"]["roles"][0]["position"] == "Concurrent Senior Vice President"
    assert raw[1]["list"].get("phones", []) == []
    assert len({person["EntityId"] for person in people}) == 3
    assert all(len(person["Occupations"]) == 1 for person in people)
    assert people[0]["Occupations"][0]["Organization"] == (
        "Government Service Insurance System"
    )
    assert [(person["Occupations"][0]["OccupationTitle"],
             person["Occupations"][0]["Department"])
            for person in (people[0], people[2])] == [
        ("Executive Vice President", "Finance Sector"),
        ("Concurrent Senior Vice President", "Financial Management Group"),
    ]
    assert people[0]["Occupations"][0]["Note"] == "Finance Sector"
    assert people[2]["Occupations"][0]["Note"] == (
        "Finance Sector > Financial Management Group"
    )
    assert [contact["Value"] for contact in people[0]["Contacts"]] == [
        "7-976-4673"
    ]
    assert people[1]["Contacts"] == []


def test_hierarchy_keeps_sector_group_and_office_and_resets_at_next_sector():
    raw, people = _records("""
    <table>
      <tr><td>Officer</td><td>Position</td><td>Contact Number/s</td></tr>
      <tr><th colspan="3" style="padding-top: 20px">Support Services Sector</th></tr>
      <tr><td>Maricar P. Enaje</td><td>Information Security Office<br>OIC Chief Information Security Officer</td><td>8-859-0328</td></tr>
      <tr><th colspan="3">Legal Services Group</th></tr>
      <tr><td>Lucio L. Yu Jr.</td><td>Acting Chief Legal Counsel</td><td>7-976-4624</td></tr>
      <tr><td>Jennifer A. Jimeno-Atienza</td><td>Litigation Office<br><b>Assistant Chief Legal Counsel</b></td><td>7-976-4900 local 3141</td></tr>
      <tr><td>Example Added Group</td><td></td><td></td></tr>
      <tr><td>Example Added Official</td><td>Example Office<br>Vice President</td><td></td></tr>
      <tr><th colspan="3" style="padding-top: 20px">Finance Sector</th></tr>
      <tr><th colspan="3">Financial Management Group</th></tr>
      <tr><td>Mario C. Angay</td><td>Concurrent Senior Vice President</td><td>7-976-4673</td></tr>
      <tr><th colspan="3" style="padding-top: 20px">Research, Innovation and Strategic Advisory</th></tr>
      <tr><td>Joseph Philip T. Andres</td><td>Acting Executive Vice President</td><td>8-479-3522</td></tr>
    </table>
    """)
    assert len(raw) == len(people) == 6
    assert raw[2]["list"]["position"] == "Litigation Office Assistant Chief Legal Counsel"
    assert raw[2]["list"]["department"] == "Legal Services Group"
    roles = [person["Occupations"][0] for person in people]
    assert [(role["OccupationTitle"], role["Department"]) for role in roles] == [
        ("OIC Chief Information Security Officer", "Information Security Office"),
        ("Acting Chief Legal Counsel", "Legal Services Group"),
        ("Assistant Chief Legal Counsel", "Litigation Office"),
        ("Vice President", "Example Office"),
        ("Concurrent Senior Vice President", "Financial Management Group"),
        ("Acting Executive Vice President", "Research, Innovation and Strategic Advisory"),
    ]
    assert [role["Note"] for role in roles] == [
        "Support Services Sector > Information Security Office",
        "Support Services Sector > Legal Services Group",
        "Support Services Sector > Legal Services Group > Litigation Office",
        "Support Services Sector > Example Added Group > Example Office",
        "Finance Sector > Financial Management Group",
        "Research, Innovation and Strategic Advisory",
    ]
    assert people[2]["Contacts"][0]["Value"] == "7-976-4900 local 3141"
