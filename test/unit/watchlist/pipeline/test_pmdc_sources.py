"""PMDC roster, required profile, and canonical mapping regression coverage."""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
import yaml
from scrapy.http import HtmlResponse

from ingestion.crawler.crawler import _find_missing_details
from ingestion.crawler.models import CrawlResult, CrawlerTask
from ingestion.crawler.spiders.genericSpider import GenericSpider
from pipelines.watchlistConfigs import WATCHLIST_CONFIGS
from services.watchlistPipeline import watchlistFileService
from services.watchlistPipeline.watchlistNormalizationService import (
    create_normalization_engines,
    normalize_record,
)
from transforms.preProcessingEngine import PreProcessingEngine


pytestmark = pytest.mark.unit
ROOT = Path(__file__).resolve().parents[4]
BOARD = "PMDC_PH_BOARD_OF_DIRECTORS"
OFFICERS = "PMDC_PH_KEY_OFFICERS"

# Names and roles reflect the inspected rosters; the HTML below is a compact
# local representation of their Elementor layout, not a live network request.
ROSTERS = {
    BOARD: [
        ("Julinette M. Bayking", "Chairperson", "bayking"),
        ("Atty. Job Adrian M. Ambrosio", "President and CEO", "ambrosio"),
        ("Roy D. Antonio", "Director", "antonio"),
        ("Atty. Joel C. Atienza", "Director", "atienza"),
        ("ATTY. Rodolfo G. Tuazon Jr.", "Director", "tuazon"),
        ("Bartolo H. Monforte", "Director", "monforte"),
        ("Thomas M. Orbos", "Director", "orbos"),
        ("ATTY. Victor Paul E. Mallillin", "Director", "mallillin"),
        ("Ramoncito B. Cabalu", "Director", "cabalu"),
        ("Rolando C. Manalo", "Director", "manalo"),
        ("Leo E. Hernandez", "Director", "hernandez"),
    ],
    OFFICERS: [
        ("Atty. Job Adrian M. Ambrosio", "President and CEO", "ambrosio"),
        ("Engr. Marites M. Reotutar", "Vice President for Operations", "reotutar"),
        ("Mary Ann P. Zarcilla", "Acting Vice President for Corporate Services", "zarcilla"),
        ("Atty. Nico Angelo C. Solon", "Corporate Secretary", "solon"),
        ("Atty. Marissa M. Torentera", "Manager, Legal Department", "torentera"),
        ("Oscar P. Yuvienco", "Manager, HR and Administration Department", "yuvienco"),
        ("Mary Ann P. Zarcilla", "Manager, Finance and Accounting Department", "zarcilla"),
        ("Geo. Mark Jim G. Balido", "Manager, Project Management Department", "balido"),
        ("Cathrine Tzaris J. Pagatpatan", "Manager, Business Development Department", "pagatpatan"),
    ],
}


def build_spider(code):
    config = WATCHLIST_CONFIGS[code]
    source = yaml.safe_load((ROOT / config["source_config"]).read_text(encoding="utf-8"))
    storage = MagicMock()
    storage.save_detail_html.return_value = "saved-profile.html"
    return GenericSpider(
        task=CrawlerTask(url=config["url"], dataset_code=code),
        crawler_config=source, storage=storage, records=[], expected_details=[],
    )


def listing(code):
    cards = []
    for name, role, slug in ROSTERS[code]:
        cards.append(
            f'<div><figure><img src="https://example.org/{slug}.jpg"></figure>'
            '<div class="elementor-image-box-content">'
            f'<h3 class="elementor-image-box-title"><a href="https://example.org/{slug}/">'
            f'{name}</a></h3><p>{role}</p></div></div>'
        )
    return '<h2>PMDC roster</h2>' + ''.join(cards)


def response(url, html, request=None):
    return HtmlResponse(url=url, body=html.encode("utf-8"), encoding="utf-8", request=request)


def profile(request, biography=True):
    name = request.cb_kwargs["list_data"]["name"]
    if "Torentera" in name:
        name = "atty. marissa marasigan torentera"
    if "Mallillin" in name:
        name = "Victor Paul E. Mallillin"
    slug = request.url.rstrip('/').split('/')[-1]
    bio = '<div data-widget_type="text-editor.default"><p>Profile biography.</p></div>' if biography else ''
    return response(request.url, (
        f'<div class="e-child"><img src="https://example.org/{slug}.jpg">'
        f'<h2>{name}</h2><div data-widget_type="text-editor.default">Position</div>'
        f'{bio}</div>'
    ), request)


@pytest.mark.parametrize("code", [BOARD, OFFICERS])
def test_roster_profiles_map_every_appearance(code):
    config = WATCHLIST_CONFIGS[code]
    assert config["schedule"] == "monthly"
    assert "minimum_record_count" not in config
    spider = build_spider(code)
    requests = list(spider.parse(response(config["url"], listing(code))))
    assert len(requests) == len(ROSTERS[code])
    assert len({r.cb_kwargs["record_id"] for r in requests}) == len(requests)

    if code == OFFICERS:
        shared = [r for r in requests if r.url.endswith('/zarcilla/')]
        assert len(shared) == 2
        assert all(r.dont_filter for r in shared)
        assert len({r.cb_kwargs["record_id"] for r in shared}) == 2

    raw = []
    for request in requests:
        raw.extend(request.callback(profile(request), **request.cb_kwargs))
    assert len(raw) == len(ROSTERS[code])
    selected, missing = _find_missing_details(spider.expected_details, raw)
    assert selected == len(raw)
    assert missing == []

    prepared = PreProcessingEngine().preprocess(raw, config["preprocessing"])
    engines = create_normalization_engines(config, code)
    records = [normalize_record(row, *engines, code) for row in prepared]
    assert len({record["EntityId"] for record in records}) == len(raw)
    for original, record in zip(raw, records):
        assert record["EntityId"] == original["source_record_id"]
        assert record["Names"] and all(n["Search_Tokens"] for n in record["Names"])
        assert record["Comments"][0]["Type"] == "Biography"
        assert "Profile biography." in record["Comments"][0]["Text"]
        assert ("Profile", original["detail_url"]) in {
            (a["Type"], a["URL"]) for a in record["Attachments"]
        }
        assert any(a["Type"] == "Photograph" for a in record["Attachments"])
        assert original["detail_file_path"] == "saved-profile.html"

    by_roster = {original["list"]["name"]: record for original, record in zip(raw, records)}
    if code == BOARD:
        mallillin = by_roster["ATTY. Victor Paul E. Mallillin"]
        assert {n["Name"] for n in mallillin["Names"]} == {
            "Victor Paul E. Mallillin", "ATTY. Victor Paul E. Mallillin"
        }
        assert not mallillin["Titles"]
    else:
        marissa = by_roster["Atty. Marissa M. Torentera"]
        assert {n["Name"] for n in marissa["Names"]} == {
            "atty. marissa marasigan torentera", "Atty. Marissa M. Torentera"
        }
        assert not marissa["Titles"]
        for name in ("Engr. Marites M. Reotutar", "Geo. Mark Jim G. Balido"):
            assert name in {n["Name"] for n in by_roster[name]["Names"]}
            assert not by_roster[name]["Titles"]
        mary = [record for original, record in zip(raw, records)
                if original["list"]["name"] == "Mary Ann P. Zarcilla"]
        assert {r["Occupations"][0]["OccupationTitle"] for r in mary} == {
            "Acting Vice President for Corporate Services", "Manager"
        }


@pytest.mark.parametrize("code", [BOARD, OFFICERS])
@pytest.mark.parametrize("failure", ["missing_biography", 404, 503])
def test_missing_required_profile_holds_run(code, failure):
    spider = build_spider(code)
    request = next(iter(spider.parse(response(WATCHLIST_CONFIGS[code]["url"], listing(code)))))
    if failure == "missing_biography":
        assert list(request.callback(profile(request, biography=False), **request.cb_kwargs)) == []
    else:
        error = SimpleNamespace(response=SimpleNamespace(status=failure))
        spider.detail_failed(SimpleNamespace(
            request=request, value=error, getErrorMessage=lambda: f"HTTP {failure}",
        ))

    selected, missing = _find_missing_details(spider.expected_details, spider.records)
    assert len(missing) == selected
    assert any(item["record_id"] == request.cb_kwargs["record_id"] for item in missing)
    result = CrawlResult(source_file_path=None, records=[], record_count=0,
                         selected_detail_count=selected, missing_details=missing)
    with patch.object(watchlistFileService.jobStateRepository, "save_state") as save:
        with pytest.raises(watchlistFileService.CrawlOnHold):
            watchlistFileService.hold_incomplete_crawl(result, Path("listing.html"), code)
    save.assert_called_once()
