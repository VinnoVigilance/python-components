"""Shared dev harness: run any watchlist pipeline stage DB-free over on-disk artifacts.

The six stages mirror the real pipeline:
    ingest -> extract -> preprocess -> prenorm -> map -> postnorm

For crawler sources the spider both fetches and extracts, so ingest is fused into
extract (there is no separate re-parseable file). Every stage reads the previous
stage's artifact and writes its own, so any stage can be run on its own once the
earlier ones have produced their output. Artifacts keep the previous testing
layout: extract/prenorm/map under data/raw/, preprocess/postnorm under data/final/;
the timestamped raw source download stays under data/downloads/.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from ingestion.crawler.interface import crawl
from ingestion.crawler.models import CrawlerTask
from ingestion.downloader import interface as downloader
from parsing.parserFactory import create_parser
from pipelines.watchlistConfigs import WATCHLIST_CONFIGS
from scripts._shared import (
    DOWNLOADS,
    RAW_DIR,
    emit,
    finish,
    load_stage_input,
)
from services.watchlistPipeline import watchlistFileService
from services.watchlistPipeline.watchlistNormalizationService import (
    create_normalization_engines,
)
from transforms.preProcessingEngine import PreProcessingEngine

STAGES = ["ingest", "extract", "preprocess", "prenorm", "map", "postnorm"]

from scripts.watchlist.sourceFiles import find_source_file


def get_config(dataset_code: str) -> dict:
    """Look up a watchlist config or exit with the known names."""
    config = WATCHLIST_CONFIGS.get(dataset_code)
    if config is None:
        raise SystemExit(
            f"Unknown list: {dataset_code}\n"
            f"Known: {', '.join(sorted(WATCHLIST_CONFIGS))}"
        )
    return config


def is_crawler(config: dict) -> bool:
    return str(config.get("download_method", "")).upper() == "CRAWLER"


def _meta_path(dataset_code: str) -> Path:
    return RAW_DIR / f"{dataset_code}_meta.json"


def read_meta(dataset_code: str) -> dict:
    path = _meta_path(dataset_code)
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def write_meta(dataset_code: str, **values) -> None:
    meta = read_meta(dataset_code)
    meta.update(
        {key: (str(value) if value is not None else None) for key, value in values.items()}
    )
    path = _meta_path(dataset_code)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(meta, indent=2), encoding="utf-8")


def find_latest_source_file(dataset_code: str, config: dict) -> Path | None:
    """Select the latest source artifact, excluding image evidence sidecars."""
    return find_source_file(DOWNLOADS, ROOT, dataset_code, config)


def _resolve_preprocessing_rules(config: dict, source_file) -> list[dict]:
    """Resolve rule paths (e.g. attachments_dir) against the source file's folder."""
    rules = deepcopy(config.get("preprocessing", []))
    for rule in rules:
        rule_config = rule.get("config", {})
        for path_field in rule.get("relative_path_fields", []):
            relative = rule_config.get(path_field)
            if relative and source_file is not None:
                rule_config[path_field] = str(Path(source_file).parent / relative)
    return rules


def stage_ingest(config: dict, dataset_code: str) -> Path | None:
    """Acquire the source FILE (file / API / bypass). None for crawler sources."""
    if is_crawler(config):
        return None
    return Path(
        watchlistFileService.acquire_source_file(config=config, downloader=downloader, dataset_code=dataset_code)
    )


def stage_extract(config: dict, dataset_code: str, source_file=None) -> tuple[list[dict], Path | None]:
    """Parser (file) or spider (crawler / saved_html) -> raw records + the source file used."""
    extraction_method = str(config.get("extraction_method", "")).upper()
    if config.get("api_config", {}).get("enrich_profiles"):
        acquisition = watchlistFileService.acquire_source(
            config=config,
            downloader=downloader,
            source_file_path=source_file,
            dataset_code=dataset_code,
        )
        return (
            list(acquisition.records or []),
            Path(acquisition.source_file_path),
        )

    if is_crawler(config):
        result = crawl(
            CrawlerTask(
                url=config["url"],
                dataset_code=dataset_code,
                source_config_path=str((ROOT / config["source_config"]).resolve()),
                download_dir=str(DOWNLOADS),
            )
        )
        src = Path(result.source_file_path) if result.source_file_path else None
        return list(result.records or []), src

    if extraction_method == "SAVED_HTML_SPIDER":
        if source_file:
            src = Path(source_file)
        else:
            src = Path(
                watchlistFileService.acquire_source(
                    config=config, downloader=downloader, dataset_code=dataset_code
                ).source_file_path
            )
        result = crawl(
            CrawlerTask(
                url=config["url"],
                dataset_code=dataset_code,
                source_config_path=str((ROOT / config["source_config"]).resolve()),
                source_file_path=str(src),
                download_dir=str(DOWNLOADS),
            )
        )
        return list(result.records or []), src

    src = source_file and Path(source_file) or find_latest_source_file(
        dataset_code, config
    )
    if src is None:
        raise SystemExit(
            f"No downloaded source file for {dataset_code}; "
            f"run: python -m scripts.watchlist.stage_ingest {dataset_code}"
        )
    parser = create_parser(file_type=config["file_type"])
    return list(parser.parse(file_path=str(src), config=config)), Path(src)


def stage_preprocess(config: dict, records: list[dict], source_file=None) -> list[dict]:
    rules = _resolve_preprocessing_rules(config, source_file)
    return PreProcessingEngine().preprocess(records=records, rules=rules)


def stage_prenorm(config: dict, records: list[dict], dataset_code: str, engines=None) -> list[dict]:
    pre_normalizer = (engines or create_normalization_engines(config, dataset_code))[0]
    return [
        pre_normalizer.pre_normalize_record(dataset_code=dataset_code, raw_json=record)
        for record in records
    ]


def stage_map(config: dict, records: list[dict], dataset_code: str, engines=None) -> list[dict]:
    mapper = (engines or create_normalization_engines(config, dataset_code))[1]
    return [mapper.map_record(record) for record in records]


def stage_postnorm(config: dict, records: list[dict], dataset_code: str, engines=None) -> list[dict]:
    post_normalizer = (engines or create_normalization_engines(config, dataset_code))[2]
    canonical = [post_normalizer.post_normalize_record(record) for record in records]
    for record in canonical:
        if not isinstance(record, dict):
            raise TypeError("Canonical record must be a dictionary.")
    return canonical


def stage_parser(description: str) -> argparse.ArgumentParser:
    """Shared argument parser for the record-transforming stage CLIs."""
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("dataset_code", help="key in WATCHLIST_CONFIGS, e.g. EU_MOST_WANTED")
    parser.add_argument("--in", dest="infile", default=None, help="override input artifact (.jsonl)")
    parser.add_argument("--out", default=None, help="override output artifact path")
    parser.add_argument("--preview", action="store_true", help="print the first --limit records")
    parser.add_argument("--limit", type=int, default=3)
    return parser


def run_chain(
    dataset_code: str,
    source_file=None,
    stop: str = "postnorm",
    preview: bool = False,
    limit: int = 3,
    quiet: bool = False,
) -> dict:
    """Run extract -> ... -> `stop` for one list, snapshotting each stage. DB-free."""
    config = get_config(dataset_code)
    summary: dict = {"dataset_code": dataset_code}

    records, src = stage_extract(config, dataset_code, source_file=source_file)
    if not is_crawler(config):
        write_meta(dataset_code, source_file=src)
    emit(dataset_code, "extract", records, quiet, preview, limit)
    summary["extract"] = len(records)
    if stop == "extract":
        return summary

    records = stage_preprocess(config, records, source_file=src)
    emit(dataset_code, "preprocess", records, quiet, preview, limit)
    summary["preprocess"] = len(records)
    if stop == "preprocess":
        return summary

    engines = create_normalization_engines(config, dataset_code)

    for stage, transform in (
        ("prenorm", stage_prenorm),
        ("map", stage_map),
        ("postnorm", stage_postnorm),
    ):
        records = transform(config, records, dataset_code, engines=engines)
        emit(dataset_code, stage, records, quiet, preview, limit)
        summary[stage] = len(records)
        if stop == stage and stage != "postnorm":
            return summary

    summary["types"] = dict(Counter(record.get("EntityType") for record in records))
    if not quiet:
        print(f"EntityType : {summary['types']}")
    return summary
