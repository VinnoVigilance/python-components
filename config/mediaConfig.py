"""Shared configuration loader for media jobs."""

from pathlib import Path
from typing import Any

import yaml


MEDIA_CONFIG_PATH = Path(__file__).with_name("mediaSources.yaml")


def load_media_config() -> dict[str, Any]:
    with MEDIA_CONFIG_PATH.open(encoding="utf-8") as file:
        config = yaml.safe_load(file)
    if not isinstance(config, dict):
        raise ValueError("Invalid mediaSources.yaml configuration.")
    return config
