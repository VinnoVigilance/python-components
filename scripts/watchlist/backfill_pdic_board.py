"""Backfill selected PDIC boards, oldest first, followed by the current board.

Run without --load to inspect acquisition without database or object-storage
loads. --load requires an empty PDIC dataset and no concurrent PDIC job.
An interrupted load can leave a historical board active; investigate before
resuming or running the live pipeline. History dates are ingestion dates.
"""

import argparse
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
from datetime import datetime
import logging
import multiprocessing
from pathlib import Path
from urllib.parse import urldefrag, urljoin, urlsplit

from parsel import Selector

from infrastructure.database.connection import get_db_connection
from ingestion.crawler.configLoader import load_crawler_config
from ingestion.crawler.interface import crawl
from ingestion.crawler.models import CrawlerTask
from ingestion.downloader import interface as downloader
from pipelines.watchlistConfigs import WATCHLIST_CONFIGS
from pipelines.watchlistPipeline import run_watchlist_pipeline
from services.watchlistPipeline import watchlistFileService


ROOT = Path(__file__).resolve().parents[2]
DATASET = "PDIC_PH_ASSOCIATED_INDIVIDUALS"
logger = logging.getLogger(__name__)


def require_empty_dataset():
    lookup = watchlistFileService.resolve_lookup_values(DATASET)
    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT EXISTS (SELECT 1 FROM raw.watchlist_file "
                "WHERE source_id = %s AND list_type_id = %s)",
                (lookup["source_id"], lookup["list_type_id"]),
            )
            if cursor.fetchone()[0]:
                raise RuntimeError(
                    "PDIC already has registered files. Refusing to replay historical "
                    "boards over existing state; review the database before proceeding."
                )


def discover_historical_pages(listing, source_url, settings):
    """Read and order dated board links from the rendered current-board page."""
    page = Selector(text=listing.read_text(encoding="utf-8"))
    links = page.xpath(settings["historical_link_selector"])
    if not links:
        raise ValueError("No historical PDIC board links found; review the page layout.")
    prefix = settings["historical_link_prefix"]
    source_host = urlsplit(source_url).hostname
    pages = []
    seen_urls = set()
    seen_dates = set()
    for link in links:
        label = " ".join(link.xpath("string(.)").get(default="").split())
        href = link.attrib.get("href", "").strip()
        if not label.startswith(prefix) or not href:
            raise ValueError(f"Invalid historical board link: {label!r}")
        try:
            date = datetime.strptime(label[len(prefix):], settings["historical_date_format"]).date()
        except ValueError as error:
            raise ValueError(f"Unrecognized historical board date: {label!r}") from error
        url = urldefrag(urljoin(source_url, href)).url
        target = urlsplit(url)
        if target.scheme not in {"http", "https"} or target.hostname != source_host:
            raise ValueError(f"Historical board link points outside PDIC: {url}")
        if url in seen_urls or date in seen_dates:
            raise ValueError(f"Duplicate historical board URL or date: {label!r}, {url}")
        seen_urls.add(url)
        seen_dates.add(date)
        pages.append((date, url))
    return sorted(pages)


def acquire_board(config, crawler_config, *, historical, listing=None):
    if listing is None:
        listing = watchlistFileService.acquire_source_file(config, downloader, DATASET)
    if historical:
        page = Selector(text=listing.read_text(encoding="utf-8"))
        headings = page.xpath(crawler_config["backfill"]["heading_selector"])
        rows = page.xpath(crawler_config["discovery"]["row_selector"])
        if len(headings) != 1 or len(rows) != 7:
            raise ValueError(
                f"{config['url']}: expected one board heading and seven board rows; "
                f"found {len(headings)} and {len(rows)}. Review this page's layout."
            )

    result = crawl(CrawlerTask(
        url=config["url"], dataset_code=DATASET, source_config=crawler_config,
        source_file_path=str(listing), download_dir=str(ROOT / "data/downloads"),
    ))
    records = list(result.records)
    incomplete = [record for record in records if record.get("detail_url") and (
        record.get("fetch_error") or not record.get("DocumentFiles")
        or not record.get("DocumentBodyText")
    )]
    if result.missing_details or result.broken_details or incomplete or len(records) != 7:
        raise ValueError(
            f"{config['url']}: incomplete board or profile/PDF: "
            f"{len(records)} records, {len(result.missing_details)} missing, "
            f"{len(result.broken_details)} broken, "
            f"{len(incomplete)} linked records without a complete PDF: "
            f"{[record.get('detail_url') for record in incomplete]}. "
            "Nothing from this page was loaded."
        )
    snapshot = watchlistFileService.finalize_document_snapshot(listing, records, config)
    return watchlistFileService.AcquisitionResult(source_file_path=snapshot, records=records)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--load", action="store_true", help="Load into an empty PDIC dataset.")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    base = WATCHLIST_CONFIGS[DATASET]
    crawler_config = load_crawler_config(str(ROOT / base["source_config"]))
    historical = crawler_config["backfill"]

    if args.load:
        require_empty_dataset()
    try:
        current_listing = watchlistFileService.acquire_source_file(base, downloader, DATASET)
        historical_pages = discover_historical_pages(current_listing, base["url"], historical)
        pages = [(url, True) for _, url in historical_pages]
        pages.append((base["url"], False))
        for url, is_historical in pages:
            config = deepcopy(base)
            config["url"] = url
            for rule in config["preprocessing"]:
                if (
                    rule.get("handler") == "set_constant_field"
                    and rule.get("config", {}).get("output_field") == "source_page_url"
                ):
                    rule["config"]["value"] = url
                    break
            else:
                raise ValueError("PDIC source_page_url preprocessing rule is missing")
            settings = deepcopy(crawler_config)
            if is_historical:
                settings["discovery"]["row_selector"] = historical["row_selector"]
                settings["discovery"]["detail_link_selector"] = historical["detail_link_selector"]
                settings["discovery"]["detail_link_attribute"] = historical["detail_link_attribute"]
                settings["direct_pdf_details"] = True
                actions = config["bypass_config"]["actions"]
                actions[0]["selector"] = historical["wait_selector"]
                actions.insert(1, deepcopy(historical["profile_collection"]))
            # Scrapy's reactor cannot be restarted within the same process.
            # Match the CIA backfill: use one fresh spawned process per page.
            with ProcessPoolExecutor(
                max_workers=1, mp_context=multiprocessing.get_context("spawn")
            ) as executor:
                acquisition = executor.submit(
                    acquire_board, config, settings, historical=is_historical,
                    listing=None if is_historical else current_listing,
                ).result()
            names = [record.get("list", {}).get("name") for record in acquisition.records]
            logger.info("%s: %d members: %s", url, len(names), ", ".join(str(n) for n in names))
            if args.load:
                # The existing pipeline reads this configuration by dataset code.
                WATCHLIST_CONFIGS[DATASET] = config
                try:
                    result = run_watchlist_pipeline(DATASET, acquisition=acquisition)
                finally:
                    WATCHLIST_CONFIGS[DATASET] = base
                logger.info("%s: %s", url, result["pipeline_result"])
    except Exception:
        logger.exception("Backfill stopped. A loaded historical board may remain active; review before rerunning.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
