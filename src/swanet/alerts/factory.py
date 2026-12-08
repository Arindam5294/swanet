"""Factory to build notifiers/subscribers from settings."""

from __future__ import annotations

from typing import Optional

from swanet.alerts.settings import AlertSettings
from swanet.alerts.telegram import TelegramNotifier
from swanet.iot.mqtt import MQTTConfig, MQTTTelemetrySubscriber, TelemetryHandler


def build_telegram(settings: AlertSettings) -> Optional[TelegramNotifier]:
    if not settings.telegram_token or not settings.telegram_chat_id:
        return None
    return TelegramNotifier(settings.telegram_token, settings.telegram_chat_id)


def build_mqtt(settings: AlertSettings, handler: TelemetryHandler) -> MQTTTelemetrySubscriber:
    config = MQTTConfig(
        host=settings.mqtt_host,
        port=settings.mqtt_port,
        username=settings.mqtt_username,
        password=settings.mqtt_password,
        topic_root=settings.mqtt_topic_root,
    )
    return MQTTTelemetrySubscriber(config, handler)
