from pathlib import Path

import yaml

from pipelines.watchlistConfigs import WATCHLIST_CONFIGS


CODE = "PHILHEALTH_BOARD_OF_DIRECTORS"


def test_philhealth_uses_monthly_html_listing_with_pdf_profiles():
    config = WATCHLIST_CONFIGS[CODE]
    assert config["dataset_name"] == CODE
    assert config["download_method"] == "HTTPS"
    assert config["schedule"] == "monthly"
    assert config["minimum_record_count"] == 20

    source_config_path = Path(__file__).resolve().parents[4] / config["source_config"]
    source_config = yaml.safe_load(source_config_path.read_text(encoding="utf-8"))
    assert source_config["record_mode"] == "list_optional_detail"
    assert source_config["detail_fetch_strategy"] == "pdf"
    assert source_config["pdf_detail"]["parser"]["mode"] == "text"
    assert source_config["storage"]["save_detail_pages"] is True
