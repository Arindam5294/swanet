"""MQTT subscriber for field telemetry ingestion."""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Callable, Coroutine
from dataclasses import dataclass
from typing import Any

from paho.mqtt.client import CallbackAPIVersion, Client, MQTTMessage  # type: ignore[attr-defined]

logger = logging.getLogger(__name__)

TelemetryHandler = Callable[[str, dict[str, Any]], Coroutine[Any, Any, None]]


@dataclass
class MQTTConfig:
    host: str = "localhost"
    port: int = 1883
    username: str | None = None
    password: str | None = None
    topic_root: str = "swanet"
    qos: int = 1


class MQTTTelemetrySubscriber:
    """Subscribe to telemetry topics and forward parsed payloads."""

    def __init__(self, config: MQTTConfig, handler: TelemetryHandler) -> None:
        self.config = config
        self.handler = handler
        self._client = Client(callback_api_version=CallbackAPIVersion.VERSION2)
        self._loop: asyncio.AbstractEventLoop | None = None

        def on_connect(
            client: Client,
            userdata: Any,
            flags: Any,
            reason_code: Any,
            properties: Any | None = None,
        ) -> None:
            logger.info("MQTT connected reason_code=%s", reason_code)
            client.subscribe(f"{config.topic_root}/+/telemetry", qos=config.qos)

        def on_message(client: Client, userdata: Any, message: MQTTMessage) -> None:
            topic = message.topic
            parts = topic.split("/")
            field_id = parts[1] if len(parts) >= 3 else "unknown"
            try:
                payload = json.loads(message.payload.decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                logger.warning("Bad MQTT payload on %s", topic)
                return
            loop = self._loop
            if loop is not None:
                coro = self.handler(field_id, payload)
                asyncio.run_coroutine_threadsafe(coro, loop)

        self._client.on_connect = on_connect
        self._client.on_message = on_message

    def set_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    def start(self) -> None:
        cfg = self.config
        if cfg.username:
            self._client.username_pw_set(cfg.username, cfg.password)
        self._client.connect(cfg.host, cfg.port)
        self._client.loop_start()

    def stop(self) -> None:
        self._client.loop_stop()
        self._client.disconnect()
