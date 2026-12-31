"""Application configuration powered by Pydantic Settings (100% env-driven)."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for the Catrina TTS Backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Identity (generic & reusable across institutions/projects)
    app_name: str = "Catrina TTS API"
    app_version: str = "0.1.0"
    organization_name: str = "Universidad Montrer"
    environment: Literal["development", "test", "production"] = "development"
    log_level: str = "INFO"

    # Networking & CORS
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:4173",
        ]
    )

    # Database (ADR-0001: PostgreSQL)
    database_url: str = "postgresql+psycopg://catrina:catrina@db:5432/catrina_tts"

    # TTS Engine (ADR-0003 / RNF-05)
    tts_engine: str = "piper"
    tts_service_url: str = "http://tts:5000"
    tts_timeout_seconds: float = 120.0

    # Audio processing & storage (Internal WAV for auditing, MP3 for export/download)
    audio_storage_dir: Path = Path("/data/audios")
    max_generation_characters: int = 20_000
    dialogue_pause_ms: int = 450
    paragraph_pause_ms: int = 900
    mp3_bitrate: str = "192k"

    # Authentication (RF-09 — pending institutional domain assignment)
    auth_mode: Literal["disabled", "google"] = "disabled"
    google_client_id: str | None = None
    allowed_email_domains: Annotated[list[str], NoDecode] = Field(default_factory=list)

    @field_validator("cors_origins", "allowed_email_domains", mode="before")
    @classmethod
    def _parse_csv_or_json_list(cls, value: object) -> list[str]:
        if value is None or value == "":
            return []
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return []
            if stripped.startswith("["):
                try:
                    parsed = json.loads(stripped)
                    if isinstance(parsed, list):
                        return [str(item).strip() for item in parsed if str(item).strip()]
                except json.JSONDecodeError:
                    pass
            return [item.strip() for item in stripped.split(",") if item.strip()]
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        return []


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance for normal application execution."""
    return Settings()
