"""Chargement des publishers activés via variables d'environnement.

Un publisher n'est activé que si ses secrets sont présents dans l'env (.env).
Aucun token => publisher ignoré (utile en dev : on peut tourner sans rien poster).
"""

from __future__ import annotations

import logging
import os

from publishers.base import Publisher
from publishers.discord_bot import DiscordPublisher
from publishers.telegram_bot import TelegramPublisher

logger = logging.getLogger(__name__)


_DISCORD_PREFIX = "DISCORD_WEBHOOK_"


def _discord_webhooks() -> tuple[dict[str, str], str | None]:
    """Lit les webhooks Discord depuis l'env.

    - DISCORD_WEBHOOK_URL        -> salon par défaut (fallback)
    - DISCORD_WEBHOOK_<BOOKMAKER> -> salon dédié (ex DISCORD_WEBHOOK_WINAMAX)
    Renvoie ({bookmaker: url}, default_url).
    """
    default = os.getenv("DISCORD_WEBHOOK_URL")
    webhooks: dict[str, str] = {}
    for key, val in os.environ.items():
        if key.startswith(_DISCORD_PREFIX) and key != "DISCORD_WEBHOOK_URL" and val:
            bookmaker = key[len(_DISCORD_PREFIX):].lower()
            webhooks[bookmaker] = val
    return webhooks, default


def load_publishers() -> list[Publisher]:
    pubs: list[Publisher] = []

    webhooks, default = _discord_webhooks()
    if webhooks or default:
        pubs.append(DiscordPublisher(webhooks, default))
        routes = ", ".join(sorted(webhooks)) or "—"
        logger.info("Publisher activé : discord (salons: %s, défaut: %s)",
                    routes, "oui" if default else "non")

    tg_token = os.getenv("TELEGRAM_TOKEN")
    tg_chat = os.getenv("TELEGRAM_CHAT_ID")
    if tg_token and tg_chat:
        pubs.append(TelegramPublisher(tg_token, tg_chat))
        logger.info("Publisher activé : telegram")

    if not pubs:
        logger.warning("Aucun publisher activé (secrets absents) — mode console")
    return pubs
