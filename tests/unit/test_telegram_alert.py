"""Tests for Telegram notifier."""

from __future__ import annotations

import asyncio

import pytest

from swanet.alerts.telegram import TelegramAlertError, TelegramNotifier


def test_notify_irrigation_message_format() -> None:
    n = TelegramNotifier(token="t", chat_id="c")

    async def capture(message: str, parse_mode: str = "markdown") -> dict:
        assert "SwanET Irrigation Alert" in message
        assert "Field-1" in message
        assert "63.4%" in message
        assert "12.3 mm" in message
        return {"ok": True}

    n.send = capture  # type: ignore[method-assign]
    asyncio.run(n.notify_irrigation("Field-1", 63.4, 12.3))


@pytest.mark.asyncio
async def test_send_http_error() -> None:
    n = TelegramNotifier(token="t", chat_id="c")

    async def boom(message: str, parse_mode: str = "markdown") -> dict:
        msg = "nope"
        raise TelegramAlertError(msg)

    n.send = boom  # type: ignore[method-assign]
    with pytest.raises(TelegramAlertError):
        await n.notify_irrigation("F", 50.0, 5.0)
