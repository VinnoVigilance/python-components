from pathlib import Path

import yaml

from pipelines.watchlistConfigs import WATCHLIST_CONFIGS


CODE = "LANDBANK_BOARD_OF_DIRECTORS_AND_MANAGEMENT_TEAM"


def test_landbank_uses_visible_bypass_browser():
    config = WATCHLIST_CONFIGS[CODE]
    assert config["dataset_name"] == "LANDBANK_BOARD_OF_DIRECTORS_AND_MANAGEMENT_TEAM"
    assert config["download_method"] == "BYPASS"
    assert config["bypass_config"]["engine"] == "stealth_browser"
    assert config["bypass_config"]["headless"] is False
    assert config["minimum_record_count"] == 10
    assert config["schedule"] == "monthly"

    source_config_path = (
        Path(__file__).resolve().parents[4]
        / config["source_config"]
    )
    source_config = yaml.safe_load(source_config_path.read_text(encoding="utf-8"))
    assert source_config["record_mode"] == "list_optional_detail"
    assert source_config["detail_fetch_strategy"] == "browser"
    assert source_config["storage"]["save_detail_pages"] is True
    assert "profile_text" in source_config["detail_fields"]
    assert "profile_image_urls" in source_config["detail_fields"]
    assert "profile_paragraphs" in source_config["detail_fields"]

    assert config["preprocessing"][-1]["handler"] == "split_field_regex"
