"""Publisher Telegram via Bot API (simple POST HTTP).

Crée un bot avec @BotFather → récupère le token (TELEGRAM_TOKEN).
Récupère l'id du salon/canal cible (TELEGRAM_CHAT_ID) : pour un canal public,
c'est @nom_du_canal ; pour un id numérique, utilise @userinfobot ou getUpdates.
"""

from __future__ import annotations

import asyncio
import logging

import aiohttp

from core.models import BoostedOdd
from publishers.base import Publisher
from publishers.format import telegram_html

logger = logging.getLogger(__name__)


class TelegramPublisher(Publisher):
    name = "telegram"

    def __init__(self, token: str, chat_id: str) -> None:
        self.token = token
        self.chat_id = chat_id

    @property
    def _url(self) -> str:
        return f"https://api.telegram.org/bot{self.token}/sendMessage"

    async def publish(self, odds: list[BoostedOdd]) -> None:
        async with aiohttp.ClientSession() as session:
            for o in odds:
                payload = {
                    "chat_id": self.chat_id,
                    "text": telegram_html(o),
                    "parse_mode": "HTML",
                    "disable_web_page_preview": True,
                }
                async with session.post(self._url, json=payload) as resp:
                    if resp.status == 429:
                        retry = float(
                            (await resp.json())
                            .get("parameters", {})
                            .get("retry_after", 1)
                        )
                        logger.warning("[telegram] rate-limit, pause %.1fs", retry)
                        await asyncio.sleep(retry)
                        async with session.post(self._url, json=payload) as r2:
                            r2.raise_for_status()
                    elif resp.status >= 400:
                        body = await resp.text()
                        raise RuntimeError(f"Telegram {resp.status}: {body[:200]}")
                await asyncio.sleep(0.1)  # Telegram ~30 msg/s max
