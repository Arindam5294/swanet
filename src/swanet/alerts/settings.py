"""Alerting configuration settings."""

from __future__ import annotations

from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class AlertSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SWANET_", env_file=".env", extra="ignore")

    telegram_token: Optional[str] = None
    telegram_chat_id: Optional[str] = None
    mqtt_host: str = "localhost"
    mqtt_port: int = 1883
    mqtt_username: Optional[str] = None
    mqtt_password: Optional[str] = None
    mqtt_topic_root: str = "swanet"
