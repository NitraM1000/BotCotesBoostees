"""Mise en forme des boosts pour chaque plateforme.

Centralisé ici pour que Discord et Telegram restent cohérents et que le style
se modifie en un seul endroit.
"""

from __future__ import annotations

import html

from core.models import BoostedOdd

# Couleur des embeds Discord par bookmaker (fallback violet Winamax-ish)
_COLORS = {
    "winamax": 0xE2001A,
    "betclic": 0x0A1E3C,
}
_DEFAULT_COLOR = 0x5865F2


def _boost_label(o: BoostedOdd) -> str:
    return f"+{o.boost_pct}%" if o.boost_pct is not None else "boost"


def discord_embed(o: BoostedOdd) -> dict:
    """Construit un embed Discord riche pour un boost."""
    fields = [{"name": "Cote", "value": f"**{o.odds_boosted}**", "inline": True}]
    if o.odds_original is not None:
        fields.append({"name": "Avant", "value": str(o.odds_original), "inline": True})
    fields.append({"name": "Boost", "value": _boost_label(o), "inline": True})

    embed = {
        "title": o.event,
        "description": o.selection,
        "color": _COLORS.get(o.bookmaker, _DEFAULT_COLOR),
        "fields": fields,
        "footer": {"text": f"{o.bookmaker.capitalize()} • {o.market}"},
    }
    if o.url:
        embed["url"] = o.url
    if o.starts_at:
        embed["timestamp"] = o.starts_at.isoformat()
    return embed


def telegram_html(o: BoostedOdd) -> str:
    """Message Telegram (parse_mode=HTML) pour un boost."""
    e = html.escape
    lines = [
        f"🔥 <b>{e(o.event)}</b>",
        f"{e(o.selection)}",
        f"💰 <b>{o.odds_boosted}</b> ({_boost_label(o)}"
        + (f", avant {o.odds_original}" if o.odds_original is not None else "")
        + ")",
        f"<i>{e(o.bookmaker.capitalize())} • {e(o.market)}</i>",
    ]
    text = "\n".join(lines)
    if o.url:
        text += f'\n<a href="{e(o.url)}">Voir le boost</a>'
    return text
