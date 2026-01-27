"""Configuration loading for Venmito Reviewer."""

from pathlib import Path
from typing import Optional

import yaml
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model: Optional[str] = None
    output_root: str = "reviews"
    stream_default: bool = False
    candidate_default: Optional[str] = None

    model_config = SettingsConfigDict(extra="ignore")


def load_settings(path: Optional[str] = None) -> Settings:
    config_path = Path(path) if path else Path("config.yaml")
    if config_path.is_file():
        data = yaml.safe_load(config_path.read_text()) or {}
        return Settings.model_validate(data)
    return Settings()
