import json
from pathlib import Path

import pytest
import yaml
from scrapy.http import HtmlResponse

from ingestion.crawler.models import CrawlerTask
from ingestion.crawler.spiders.savedHtmlSpider import SavedHtmlSpider
from pipelines.watchlistConfigs import WATCHLIST_CONFIGS
from services.watchlistPipeline import watchlistNormalizationService as norm
from transforms.preProcessingEngine import PreProcessingEngine

ROOT = Path(__file__).resolve().parents[4]
CONFIG = WATCHLIST_CONFIGS["GSIS_BOARD_OF_TRUSTEES"]
pytestmark = pytest.mark.unit


@pytest.fixture(scope="module")
def gsis_engines():
    return norm.create_normalization_engines(CONFIG, CONFIG["dataset_name"])


def test_gsis_uses_browser_collection():
    assert CONFIG["download_method"] == "BYPASS"
    assert CONFIG["bypass_config"]["challenge"] == "cloudflare"
    assert "Chairperson" in CONFIG["bypass_config"]["validation"]["required_content"]
    assert "min_size_bytes" not in CONFIG["bypass_config"]["validation"]
    assert CONFIG["minimum_record_count"] == 10


def test_gsis_extracts_board_cards_only(gsis_engines):
    markup = """
    <style>
      .mainchairman .infoboxpic {background-image: url('/chair.jpg');}
      .maininfocorsec .infoboxpic {background-image: url('/secretary.jpg');}
    </style>
    <div class="cardcont chaircard"><div class="pname"><b>Atty. Example<br>Chair</b><br>Chairperson
      <div>Age: 72</div></div></div>
    <div class="cardcont pgmcard"><div class="pname"><b>Example<br>Manager</b><br>President and<br>General Manager</div></div>
    <div class="cardcont escuderocard"><div class="pname"><b>Example Trustee</b><br>Trustee</div></div>
    <div class="cardcont cardcorsec"><div class="pname"><b>Example Secretary</b><br>Corporate Secretary</div></div>
    <div class="maininfo mainescudero"><div class="nameholder">Example Trustee<br>Trustee</div>
      <div class="infotext">Date of Assumption to Office: 2 May 2025<p>Trustee biography.</p></div></div>
    <div class="maininfo mainchairman"><div class="infoboxpic"></div>
      <div class="nameholder">Atty. Example<br>Chair<br>Chairperson</div>
      <div class="infotext">Date of Assumption to Office: Appointment Date: June 8, 2026<p>Legal career.</p></div></div>
    <div class="maininfo mainpgm"><div class="nameholder">Example Manager<br>President and General Manager</div>
      <div class="infotext">Date of Assumption to Office: 5 July 2022<p>Banking career.</p></div></div>
    <div class="maininfo maininfocorsec"><div class="infoboxpic"></div>
      <div class="nameholder">Example Secretary<br>Corporate Secretary</div>
      <div class="infotext">Date of Assumption to Office: 26 November 2025<p>Secretary biography.</p></div></div>
    """
    crawler_config = yaml.safe_load((ROOT / CONFIG["source_config"]).read_text(encoding="utf-8"))
    spider = SavedHtmlSpider(
        task=CrawlerTask(url=CONFIG["url"], dataset_code=CONFIG["dataset_name"]),
        crawler_config=crawler_config, storage=None, records=[], expected_details=[],
    )
    response = HtmlResponse(url=CONFIG["url"], body=markup.encode(), encoding="utf-8")
    rows = list(spider.parse(response))
    assert [row["list"]["name"] for row in rows] == [
        "Atty. Example Chair", "Example Manager", "Example Trustee", "Example Secretary",
    ]
    prepared = PreProcessingEngine().preprocess(rows, CONFIG["preprocessing"])
    people = [norm.normalize_record(row, *gsis_engines, dataset_code=CONFIG["dataset_name"])
              for row in prepared]
    assert [person["Occupations"][0]["OccupationTitle"] for person in people] == [
        "Chairperson", "President and General Manager", "Trustee", "Corporate Secretary",
    ]
    assert len({person["EntityId"] for person in people}) == 4
    assert people[0]["Sources"][0].get("Note", "") == ""
    assert len(people[0]["Comments"]) == 1
    assert people[0]["Comments"][0]["Type"] == "Biography"
    assert "Legal career." in people[0]["Comments"][0]["Text"]
    assert people[0]["additionalInfo"] == [{"Type": "Age", "Value": "72"}]
    assert people[0]["Occupations"][0]["SinceYear"] == "2026"
    assert people[0]["Occupations"][0]["SinceMonth"] == "06"
    assert people[0]["Attachments"][0]["URL"] == "https://www.gsis.gov.ph/chair.jpg"
    assert "Banking career." in people[1]["Comments"][0]["Text"]
    assert people[2]["Occupations"][0]["SinceMonth"] == "05"
    assert people[3]["Occupations"][0]["SinceYear"] == "2025"
    assert people[3]["Attachments"][0]["URL"] == "https://www.gsis.gov.ph/secretary.jpg"


def test_gsis_rejects_mismatched_profile():
    markup = """
    <div class="cardcont chaircard"><div class="pname"><b>Example Chair</b><br>Chairperson</div></div>
    <div class="mainchairman"><div class="nameholder">Different Person<br>Chairperson</div>
      <div class="infotext">Biography.</div></div>
    """
    crawler_config = yaml.safe_load((ROOT / CONFIG["source_config"]).read_text(encoding="utf-8"))
    spider = SavedHtmlSpider(
        task=CrawlerTask(url=CONFIG["url"], dataset_code=CONFIG["dataset_name"]),
        crawler_config=crawler_config, storage=None, records=[], expected_details=[],
    )
    with pytest.raises(ValueError, match="does not match"):
        list(spider.parse(HtmlResponse(url=CONFIG["url"], body=markup.encode(), encoding="utf-8")))


def test_gsis_board_mapping(gsis_engines):
    code = CONFIG["dataset_name"]
    fixture = ROOT / "test" / "fixtures" / "sources" / f"{code}_raw_sample.jsonl"
    raw = json.loads(fixture.read_text(encoding="utf-8"))
    raw["list"]["profile"] = {
        "biography": "Date of Assumption to Office: 2 May 2025\nExample biography.",
        "image_url": None,
    }
    [record] = PreProcessingEngine().preprocess([raw], CONFIG["preprocessing"])
    person = norm.normalize_record(record, *gsis_engines, dataset_code=code)
    assert person["EntityId"].startswith("GSIS-BOARD-")
    assert person["Names"][0]["Name"] == raw["list"]["name"]
    [source] = person["Sources"]
    assert source["SourceName"] == "GSIS"
    assert source["ListName"] == code
    assert source["SourceURL"] == CONFIG["url"]
    assert source["SourceRecordId"] == ""
    assert person["RiskCategory"]["RiskModelEnabled"] is False
    assert person["RiskCategory"]["Labels"][0]["Value"] == "SOE Associated Individuals"
    [role] = person["Occupations"]
    assert role["Organization"] == "Government Service Insurance System"
    assert role["OccupationTitle"] == "Trustee"


@pytest.mark.parametrize("name", [
    "Atty. Ricardo Alejandro R. Blancaflor",
    'Jose Arnulfo “Wick” A. Veloso',
    "Evelina G. Escudero PhD",
    "Atty. Garry V. De Guzman, CPA",
    "Cenon C. Audencial, Jr.",
])
def test_gsis_preserves_full_name_without_source_specific_split(gsis_engines, name):
    raw = {"list": {"name": name, "profile": {"biography": "Example biography."}}}
    [record] = PreProcessingEngine().preprocess([raw], CONFIG["preprocessing"])
    person = norm.normalize_record(record, *gsis_engines, dataset_code=CONFIG["dataset_name"])
    [primary] = person["Names"]
    assert primary["Name"] == name
    assert primary["FirstName"] == ""
    assert primary["Middle Name"] == ""
    assert primary["Last Name"] == ""
