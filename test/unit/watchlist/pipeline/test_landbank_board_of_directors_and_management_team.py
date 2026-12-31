"""Regression tests for the Landbank board and management source."""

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
CODE = "LANDBANK_BOARD_OF_DIRECTORS_AND_MANAGEMENT_TEAM"
CONFIG = WATCHLIST_CONFIGS[CODE]


def listing_html():
    return """
    <main>
      <p><span>as of May 2026</span></p>
      <div class="rounded-[16px] shadow-sm"><div class="p-4"><div>Frederick D. Go</div><div>Secretary - Department of Finance</div></div>
        <img src="/images/frederick.jpg" alt="Frederick portrait">
        <a href="/board-of-directors-and-management-team/frederick-d-go">Read More</a></div>
      <h2>Management Team</h2>
      <div class="rounded-[16px] shadow-sm"><div class="p-4"><div>Lynette V. Ortiz</div><div>President and CEO</div></div>
        <img src="/images/lynette.jpg" alt="Lynette portrait">
        <a href="/board-of-directors-and-management-team/lynette-v-ortiz">Read More</a></div>
    </main>
    """


def detail_html(name, position):
    slug = name.lower().replace(" ", "-").replace(".", "")
    return f"""
    <html>
      <head>
        <meta name="description" content="Official profile for {name}">
        <meta property="og:image" content="/images/{slug}-og.jpg">
        <link rel="canonical" href="https://www.landbank.com/profile/{slug}">
      </head>
      <body>
        <main>
          <h1>{name}</h1>
          <p>{position}</p>
          <div class="tinymce-content">
            <p><strong>{name.upper()}</strong> is a public official.</p>
            <p>Graduated from the University of the Philippines in 1998.</p>
            <ul><li>Public service and banking experience since 2001.</li></ul>
            <img class="rounded-full" src="/images/{slug}.jpg" alt="{name} official portrait">
            <a href="mailto:profile@landbank.com">Email</a>
            <a href="tel:+63284057000">Telephone</a>
          </div>
        </main>
        <footer>Footer text must not be part of the profile.</footer>
      </body>
    </html>
    """


@pytest.fixture(scope="module")
def engines():
    return create_normalization_engines(CONFIG, CODE)


def extracted_records(html):
    source_config = yaml.safe_load(
        (ROOT / CONFIG["source_config"]).read_text(encoding="utf-8")
    )
    source_config["detail_fetch_strategy"] = "direct"
    source_config["storage"]["save_detail_pages"] = False
    spider = SavedHtmlSpider(
        task=CrawlerTask(url=CONFIG["url"], dataset_code=CODE),
        crawler_config=source_config,
        storage=MagicMock(), records=[], expected_details=[],
    )
    response = HtmlResponse(url=CONFIG["url"], body=html.encode(), encoding="utf-8")
    detail_requests = list(spider.parse(response))
    assert len(detail_requests) == 2

    extracted = []
    for request in detail_requests:
        list_data = request.cb_kwargs["list_data"]
        detail_response = HtmlResponse(
            url=request.url,
            body=detail_html(list_data["name"], list_data["position"]).encode(),
            encoding="utf-8",
            request=request,
        )
        extracted.extend(
            spider.parse_detail(detail_response, **request.cb_kwargs)
        )

    return extracted


def records(html, engines):
    extracted = extracted_records(html)
    prepared = PreProcessingEngine().preprocess(extracted, CONFIG["preprocessing"])
    return [normalize_record(row, *engines, CODE) for row in prepared]


def test_extracts_both_sections_and_canonical_source_metadata(engines):
    result = records(listing_html(), engines)
    assert {item["Names"][0]["Name"] for item in result} == {
        "Frederick D. Go", "Lynette V. Ortiz"
    }
    official = result[0]
    assert official["EntityType"] == "Individual"
    assert official["Names"][0]["Name"].startswith("Frederick")
    assert official["Sources"][0]["SourceType"] == "Official"
    assert official["Sources"][0]["DatasetCategory"] == ["SOE Associated Individuals"]
    assert official["Sources"][0]["ListName"] == CODE
    assert official["Occupations"][0]["Note"] == "Board of Directors"
    assert result[1]["Occupations"][0]["Note"] == "Management Team"
    assert official["EntityId"]
    assert all(
        "SourceRecordId" not in source
        for item in result
        for source in item.get("Sources", [])
    )


def test_extracts_detail_text_metadata_and_attachments(engines):
    raw = extracted_records(listing_html())
    prepared = PreProcessingEngine().preprocess(raw, CONFIG["preprocessing"])

    first = prepared[0]
    assert first["source_record_id"]
    assert first["list"]["card_image_url"].endswith("/images/frederick.jpg")
    assert first["list"]["as_of_text"] == "as of May 2026"
    assert first["effective_month"] == "May"
    assert first["effective_year"] == "2026"
    assert "Graduated from the University of the Philippines" in first["detail"]["profile_text"]
    assert "Footer text must not be part" not in first["detail"]["profile_text"]
    assert first["detail"]["profile_headings"] == ["Frederick D. Go"]
    assert first["detail"]["profile_paragraphs"]
    assert first["detail"]["profile_list_items"] == [
        "Public service and banking experience since 2001."
    ]
    assert first["detail"]["profile_image_urls"] == [
        "https://www.landbank.com/images/frederick-d-go.jpg"
    ]
    assert first["detail"]["profile_email_urls"] == [
        "mailto:profile@landbank.com"
    ]
    assert first["detail"]["profile_phone_urls"] == [
        "tel:+63284057000"
    ]
    assert first["attachments"] == [
        {"type": "DETAIL_PAGE", "url": first["detail_url"]},
        {
            "type": "Photograph",
            "url": "https://www.landbank.com/images/frederick-d-go.jpg",
            "metadata": {"alt": "Frederick D. Go official portrait"},
        },
    ]

    canonical = normalize_record(first, *engines, CODE)
    assert canonical["EntityId"] == first["source_record_id"]
    assert all(
        "SourceRecordId" not in source
        for source in canonical.get("Sources", [])
    )
    comments = canonical["Comments"]
    assert comments == [{
        "Type": "Biography",
        "Text": first["detail"]["profile_text"],
    }]
    assert canonical["Dates"][0]["Type"] == "Listing Date"
    assert {attachment["Type"] for attachment in canonical["Attachments"]} >= {
        "DETAIL_PAGE", "Photograph"
    }
    assert any(
        attachment["URL"].endswith("/images/frederick.jpg")
        for attachment in canonical["Attachments"]
    )
