"""Application configuration (Pydantic Settings)."""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Database
    database_url: str = Field(
        default="postgresql+asyncpg://postgres:postgres@localhost:5432/swanet",
        description="Async SQLAlchemy database URL",
    )

    # API
    api_host: str = Field(default="0.0.0.0", description="API bind host")
    api_port: int = Field(default=8000, description="API bind port")
    api_workers: int = Field(default=1, description="Uvicorn workers")
    log_level: str = Field(default="INFO", description="Logging level")

    # Rate limiting
    rate_limit_requests: int = Field(default=100, description="Requests per window")
    rate_limit_window_seconds: int = Field(default=60, description="Rate limit window")

    # ML
    model_path: str = Field(default="./models/et0_forecaster.json")
    retrain_interval_hours: int = Field(default=24)

    # Dashboard
    dashboard_port: int = Field(default=8501)


@lru_cache
def get_settings() -> Settings:
    return Settings()
