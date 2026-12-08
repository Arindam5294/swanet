"""Tests for MQTT subscriber."""

from __future__ import annotations

import asyncio
import json

from swanet.iot.mqtt import MQTTConfig, MQTTTelemetrySubscriber


def test_topic_split_and_handler_invocation() -> None:
    received: list[tuple[str, dict]] = []

    async def handler(field_id: str, payload: dict) -> None:
        received.append((field_id, payload))

    sub = MQTTTelemetrySubscriber(MQTTConfig(), handler)
    loop = asyncio.new_event_loop()
    sub.set_loop(loop)

    class FakeMsg:
        topic = "swanet/field42/telemetry"
        payload = json.dumps({"soil_vwc": 0.22}).encode()

    async def trigger() -> None:
        sub._client.on_message(None, None, FakeMsg())  # type: ignore[attr-defined]

    loop.run_until_complete(trigger())
    loop.run_until_complete(asyncio.sleep(0.05))
    loop.close()

    assert received[0][0] == "field42"
    assert received[0][1] == {"soil_vwc": 0.22}
