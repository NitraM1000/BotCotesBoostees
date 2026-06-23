"""Publisher Discord via webhook (simple POST HTTP, pas de gateway).

Routage par bookmaker : un salon (= un webhook) par bookmaker.
Crée un salon Discord par bookmaker (ex #winamax), puis dans chaque salon :
Modifier le salon → Intégrations → Webhooks → Nouveau webhook → copier l'URL.

Config via .env :
    DISCORD_WEBHOOK_WINAMAX=https://discord.com/api/webhooks/...
    DISCORD_WEBHOOK_BETCLIC=https://discord.com/api/webhooks/...
    DISCORD_WEBHOOK_URL=...   # optionnel : salon par défaut (bookmaker non mappé)
"""

from __future__ import annotations

import asyncio
import logging
from collections import defaultdict

import aiohttp

from core.models import BoostedOdd
from publishers.base import Publisher
from publishers.format import discord_embed

logger = logging.getLogger(__name__)

# Discord : max 10 embeds par message webhook
_MAX_EMBEDS = 10


class DiscordPublisher(Publisher):
    name = "discord"

    def __init__(self, webhooks: dict[str, str], default: str | None = None) -> None:
        # webhooks : {bookmaker -> url}, default : salon de repli si non mappé
        self.webhooks = webhooks
        self.default = default

    def _route(self, bookmaker: str) -> str | None:
        return self.webhooks.get(bookmaker, self.default)

    async def publish(self, odds: list[BoostedOdd]) -> None:
        # Groupe les boosts par bookmaker -> chaque groupe vers son salon
        by_book: dict[str, list[BoostedOdd]] = defaultdict(list)
        for o in odds:
            by_book[o.bookmaker].append(o)

        async with aiohttp.ClientSession() as session:
            for bookmaker, group in by_book.items():
                url = self._route(bookmaker)
                if not url:
                    logger.warning(
                        "[discord] pas de salon pour '%s' (ni webhook dédié ni défaut) "
                        "— %d boost(s) non postés", bookmaker, len(group),
                    )
                    continue
                await self._send_embeds(session, url, [discord_embed(o) for o in group])

    async def _send_embeds(self, session, url: str, embeds: list[dict]) -> None:
        for i in range(0, len(embeds), _MAX_EMBEDS):
            chunk = embeds[i : i + _MAX_EMBEDS]
            async with session.post(url, json={"embeds": chunk}) as resp:
                if resp.status == 429:  # rate limit
                    retry = float((await resp.json()).get("retry_after", 1))
                    logger.warning("[discord] rate-limit, pause %.1fs", retry)
                    await asyncio.sleep(retry)
                    async with session.post(url, json={"embeds": chunk}) as r2:
                        r2.raise_for_status()
                elif resp.status >= 400:
                    body = await resp.text()
                    raise RuntimeError(f"Discord {resp.status}: {body[:200]}")
            await asyncio.sleep(0.5)  # politesse entre les messages
