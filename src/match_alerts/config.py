"""Application settings, loaded from environment variables or a .env file."""
from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    provider: Literal["mock", "api_football"] = "mock"

    api_football_key: str = ""
    api_football_base_url: str = "https://v3.football.api-sports.io"
    league_ids: str = ""  # comma-separated, e.g. "39,253"
    max_matches: int = 3
    min_requests_remaining: int = 5

    discord_webhook_url: str = ""
    database_url: str = "sqlite:///match_alerts.db"

    poll_interval_seconds: float = 300
    rules_file: str = "config/rules.yaml"
    log_level: str = "INFO"

    @property
    def league_id_list(self) -> list[int]:
        return [int(part) for part in self.league_ids.split(",") if part.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
