"""Offline regression tests for the PCO directory configuration and workbook rules."""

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
LIST = "PCO_PH_OFFICIALS_DIRECTORY"
CONFIG = WATCHLIST_CONFIGS[LIST]
TRUNKS = ("8733-07-90", "8733-12-06", "8733-36-30", "8734-56-11")


@pytest.fixture(scope="module")
def engines():
    return create_normalization_engines(CONFIG)


def directory_html(organization="Example Communications Office", address="42 Example St., Philippines",
                   trunks=" | ".join(TRUNKS), changed_agency=False):
    agency_contact = ("Tel. Nos: (028) 734-2118(028) 734-2120 Local 100 – 101 / "
                      + ("415" if changed_agency else "414"))
    return f"""
    <div id="pcoo-directory"><header><h3>{organization}</h3>
      <div>Address: {address}</div><div>Trunk Lines: {trunks}</div></header>
      <table id="pco-official-table"><tbody>
        <tr><td>Atty. Example Official, PhD</td><td>Director</td><td>Loc. 301</td></tr>
      </tbody></table>
      <table id="pco-division-table"><tbody>
        <tr><td>Division Person</td><td>Officer</td><td>Example Division</td><td>Loc. 119 and 120</td></tr>
        <tr><td>Direct Person</td><td>Officer</td><td>Example Division</td><td>8733-36-30</td></tr>
      </tbody></table>
      <table id="pco-attached-agencies-table"><tbody>
        <tr><td>Agency Person</td><td>Example Agency</td><td>Director</td>
          <td>{agency_contact}</td><td>5 Agency St., Manila</td></tr>
        <tr><td>Fax Person</td><td>Example Agency</td><td>Director</td>
          <td>Tel: 8733-1111 Fax: 8733-2222</td><td>6 Agency St., Manila</td></tr>
      </tbody></table>
    </div>
    """


def records(html, engines):
    crawler_config = yaml.safe_load((ROOT / CONFIG["source_config"]).read_text(encoding="utf-8"))
    spider = SavedHtmlSpider(
        task=CrawlerTask(url=CONFIG["url"], source_name=CONFIG["source_name"], list_name=LIST),
        crawler_config=crawler_config, storage=MagicMock(), records=[], expected_details=[],
    )
    response = HtmlResponse(url=CONFIG["url"], body=html.encode("utf-8"), encoding="utf-8")
    extracted = list(spider.parse(response))
    prepared = PreProcessingEngine().preprocess(extracted, CONFIG["preprocessing"])
    return {row["list"]["name"]: normalize_record(row, CONFIG, *engines) for row in prepared}


def values(person, kind):
    return {item["Value"] for item in person["Contacts"] if item["Type"] == kind}


def test_three_tables_dynamic_header_titles_and_addresses(engines):
    result = records(directory_html(), engines)
    assert len(result) == 5
    official = result["Atty. Example Official, PhD"]
    assert official["Names"][0]["Name"] == "Example Official"
    assert official["Names"][0]["Note"] == "Atty. Example Official, PhD"
    assert official["Titles"][0]["Title"] == "Atty."
    assert official["Occupations"][0]["Organization"] == "Example Communications Office"
    assert official["Addresses"][0]["FullAddress"] == "Address: 42 Example St., Philippines"
    assert official["Addresses"][0]["Country"] == "Philippines"
    assert values(official, "Phone") == {f"{n} ext. 301" for n in TRUNKS}
    assert official["Sources"][0]["SourceName"] == "PCO_PH"
    assert official["Sources"][0]["ListName"] == LIST
    agency = result["Agency Person"]
    assert agency["Addresses"][0]["FullAddress"] == "5 Agency St., Manila"
    assert agency["Addresses"][0]["Country"] == ""
    assert len(agency["Addresses"]) == 1


def test_extensions_direct_number_and_agency_pairing(engines):
    result = records(directory_html(), engines)
    assert values(result["Division Person"], "Phone") == {
        f"{number} ext. {extension}" for number in TRUNKS for extension in (119, 120)
    }
    assert values(result["Direct Person"], "Phone") == {"8733-36-30"}
    assert values(result["Agency Person"], "Phone") == {
        "(028) 734-2118 ext. 100", "(028) 734-2118 ext. 101", "(028) 734-2120 ext. 414"
    }
    assert values(result["Fax Person"], "Phone") == {"8733-1111"}
    assert values(result["Fax Person"], "Fax") == {"8733-2222"}


def test_changed_agency_contact_does_not_apply_special_pairing(engines):
    person = records(directory_html(changed_agency=True), engines)["Agency Person"]
    phones = values(person, "Phone")
    assert "(028) 734-2118 ext. 100" not in phones
    assert "(028) 734-2120 ext. 414" not in phones
    assert "(028) 734-2118" in phones and "(028) 734-2120" in phones
    assert "100 – 101 / 415" in person["Occupations"][0]["Note"]


def test_changed_header_values_flow_to_output(engines):
    result = records(directory_html(organization="Updated Office", address="99 New St., Philippines",
                                    trunks="9000-1111 | 9000-2222"), engines)
    official = result["Atty. Example Official, PhD"]
    assert official["Occupations"][0]["Organization"] == "Updated Office"
    assert official["Addresses"][0]["FullAddress"] == "Address: 99 New St., Philippines"
    assert values(official, "Phone") == {"9000-1111 ext. 301", "9000-2222 ext. 301"}
