"""Regression coverage for the Pag-IBIG senior vice presidents directory."""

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


CODE = "PAGIBIG_PH_SENIOR_VICE_PRESIDENTS"
CONFIG = WATCHLIST_CONFIGS[CODE]
ROOT = Path(__file__).resolve().parents[4]


def parse_listing():
    source_config = yaml.safe_load(
        (ROOT / CONFIG["source_config"]).read_text(encoding="utf-8")
    )
    spider = SavedHtmlSpider(
        task=CrawlerTask(url=CONFIG["url"], dataset_code=CODE),
        crawler_config=source_config,
        storage=MagicMock(),
        records=[],
        expected_details=[],
    )
    html = """
    <section id="senior-vice-presidents">
      <article class="senior-vp-card"><h2>Atty. Jane D. Cruz</h2>
        <p class="trustee-position">Senior Vice President</p>
        <p class="trustee-affiliation">Legal Sector</p></article>
      <article class="senior-vp-card"><h2>Jane D. Cruz</h2>
        <p class="trustee-position">Senior Vice President</p>
        <p class="trustee-affiliation">Finance Sector</p></article>
      <article class="senior-vp-card"><h2>—</h2>
        <p class="trustee-position">Senior Vice President</p></article>
      <article class="senior-vp-card"><h2>-</h2></article>
      <article class="senior-vp-card"><h2> </h2></article>
    </section>
    <section id="other"><article class="senior-vp-card">
      <h2>Other Person</h2></article></section>
    """
    response = HtmlResponse(url=CONFIG["url"], body=html.encode("utf-8"), encoding="utf-8")
    return list(spider.parse(response))


@pytest.mark.unit
def test_named_cards_flow_through_normalization():
    records = parse_listing()
    assert len(records) == 2
    assert [r["list"]["name"] for r in records] == ["Atty. Jane D. Cruz", "Jane D. Cruz"]

    processed = PreProcessingEngine().preprocess(records, CONFIG["preprocessing"])
    engines = create_normalization_engines(CONFIG, CODE)
    attorney, other = [normalize_record(r, *engines, dataset_code=CODE) for r in processed]

    assert attorney["Names"][0]["Name"] == "Jane D. Cruz"
    assert attorney["Titles"][0]["Title"] == "Atty."
    assert not other["Titles"]
    assert attorney["Occupations"][0]["OccupationTitle"] == "Senior Vice President"
    assert attorney["Occupations"][0]["Department"] == "Legal Sector"
    assert attorney["Occupations"][0]["Organization"] == "Home Development Mutual Fund (Pag-IBIG Fund)"
    assert other["Occupations"][0]["Department"] == "Finance Sector"


@pytest.mark.unit
def test_identity_uses_name_and_sector_and_is_stable():
    sample = {"list": {"name": "Jane D. Cruz", "sector": "Legal Sector"}}
    another_sector = {"list": {"name": "Jane D. Cruz", "sector": "Finance Sector"}}
    first, repeat, different = PreProcessingEngine().preprocess(
        [sample, sample, another_sector], CONFIG["preprocessing"]
    )
    assert first["source_record_id"] == repeat["source_record_id"]
    assert first["source_record_id"] != different["source_record_id"]
    assert first["source_record_id"].startswith("PAGIBIG-PH-SVP-")
