"""Telegram alert notifier via Bot API HTTP POST."""

from __future__ import annotations

import logging
from typing import Any, cast

import httpx

logger = logging.getLogger(__name__)


class TelegramAlertError(Exception):
    """Raised when sending a Telegram alert fails."""


class TelegramNotifier:
    """Sends alerts to a Telegram chat via Bot API sendMessage."""

    def __init__(self, token: str, chat_id: str, timeout: float = 10.0) -> None:
        self.token = token
        self.chat_id = chat_id
        self.timeout = timeout
        self._base = f"https://api.telegram.org/bot{token}"

    def _url(self, method: str) -> str:
        return f"{self._base}/{method}"

    async def send(self, message: str, parse_mode: str = "markdown") -> dict[str, Any]:
        payload = {
            "chat_id": self.chat_id,
            "text": message,
            "parse_mode": parse_mode,
            "disable_web_page_preview": True,
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(self._url("sendMessage"), json=payload)
                resp.raise_for_status()
                data = cast(dict[str, Any], resp.json())
                if not data.get("ok"):
                    msg = f"Telegram API error: {data}"
                    raise TelegramAlertError(msg)
                return data
        except (httpx.HTTPError, TelegramAlertError) as exc:
            logger.error("Telegram send failed: %s", exc)
            raise TelegramAlertError(str(exc)) from exc

    async def notify_irrigation(self, field: str, depletion_pct: float, raw: float) -> None:
        msg = (
            "💧 *SwanET Irrigation Alert*\n"
            f"- Field: `{field}`\n"
            f"- Root zone depletion: **{depletion_pct:.1f}%** (threshold reached)\n"
            f"- Recommended net depth: **{raw:.1f} mm**\n\n"
            "Action: schedule irrigation. Not Financial Advice."
        )
        await self.send(msg)
