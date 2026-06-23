"""Adaptateur Winamax.

Constat de prototypage (2026-06, validé sur capture réelle PRELOADED_STATE) :
- winamax.fr/paris-sportifs est une SPA : la page HTML est une coquille vide,
  toutes les cotes sont injectées par le JS dans `window.PRELOADED_STATE`.
- L'accès HTTP direct (urllib/aiohttp, même headers navigateur) renvoie 403 :
  WAF anti-bot (type DataDome) exigeant un challenge JS.
  => Collecte via **Playwright** (headless), qui exécute le JS puis lit
     `window.PRELOADED_STATE`. (cf. CLAUDE.md §5, fallback navigateur.)

Structure réelle de PRELOADED_STATE (maps indexées par id) :
    sports[sportId]        : {sportName, categories, ...}
    matches[matchId]       : {title, sportId, matchStart (epoch s), ...}
    bets[betId]            : {matchId, marketId, specialBetValue, outcomes:[oid]}
    outcomes[outcomeId]    : {betId, label, ...}
    odds[outcomeId]        : float décimal direct (ex 1.37, 7, 500) — PAS d'encodage

⭐ Les cotes boostées sont regroupées dans un **sport dédié** :
   sport id 100000 = "Cotes boostées". Tout match sous ce sportId est un boost.
   (Confirmé : sports[100000].sportName == "Cotes boostées".)

`parse_preloaded_state` est une **fonction pure** testable sur fixture, sans
réseau ni navigateur (cf. tests/adapters/).
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from adapters.base import BookmakerAdapter
from core.models import BoostedOdd

logger = logging.getLogger(__name__)

# Page regroupant les cotes boostées (sport dédié 100000)
BOOST_SPORT_ID = 100000
WINAMAX_BOOST_URL = "https://www.winamax.fr/paris-sportifs/sports/100000"


# --------------------------------------------------------------------------- #
# Parsing : fonction pure, testable sur fixture                               #
# --------------------------------------------------------------------------- #

def _as_float(v) -> float | None:
    """Cote Winamax = décimal direct (int ou float). None si invalide."""
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, dict):  # filet : si une variante objet apparaissait
        for k in ("odds", "value", "boostedOdds"):
            if k in v:
                return _as_float(v[k])
    return None


def _original_odds(bet: dict) -> float | None:
    """Ancienne cote, portée par le bet (`previousOdd`) -> sert au boost_pct."""
    return _as_float(bet.get("previousOdd"))


def _clean_event(title: str) -> str:
    """'Cote Boostée : Pays-Bas - Suède' -> 'Pays-Bas - Suède'."""
    for prefix in ("La Grosse Cote Boostée :", "Cote Boostée :", "Cote boostée :"):
        if title.startswith(prefix):
            return title[len(prefix):].strip()
    return title.strip()


def _parse_start(match: dict) -> datetime | None:
    ts = match.get("matchStart") or match.get("startTime")
    if not ts:
        return None
    try:
        return datetime.fromtimestamp(int(ts), tz=timezone.utc)  # epoch s
    except (ValueError, TypeError, OSError):
        return None


def parse_preloaded_state(state: dict, boost_sport_id: int = BOOST_SPORT_ID) -> list[BoostedOdd]:
    """Transforme un PRELOADED_STATE Winamax en BoostedOdd (boosts uniquement).

    Stratégie : retenir les matchs dont `sportId == boost_sport_id` (sport
    "Cotes boostées"), puis émettre une cote par sélection de leurs paris.
    """
    matches = state.get("matches") or {}
    bets = state.get("bets") or {}
    outcomes = {str(k): v for k, v in (state.get("outcomes") or {}).items()}
    odds = {str(k): v for k, v in (state.get("odds") or {}).items()}

    # matchs boostés
    boost_matches = {
        str(mid): m for mid, m in matches.items()
        if str(m.get("sportId")) == str(boost_sport_id)
    }
    if not boost_matches:
        logger.warning(
            "[winamax] aucun match sous le sport boosts (%s) dans PRELOADED_STATE "
            "— capture faite hors de la page Cotes boostées ?", boost_sport_id,
        )
        return []

    results: list[BoostedOdd] = []
    for bet in bets.values():
        mid = str(bet.get("matchId"))
        match = boost_matches.get(mid)
        if match is None:
            continue
        market = bet.get("betTitle") or bet.get("betTypeName") or "Cote boostée"
        original = _original_odds(bet)
        event = _clean_event(match.get("title") or match.get("name") or "?")
        for oid in bet.get("outcomes", []):
            outcome = outcomes.get(str(oid))
            if not outcome:
                continue
            boosted = _as_float(odds.get(str(oid)))
            if boosted is None:
                continue
            results.append(
                BoostedOdd(
                    bookmaker="winamax",
                    event=event,
                    sport=str(match.get("sportId") or "") or None,
                    market=str(market),
                    selection=outcome.get("label") or "?",
                    odds_boosted=boosted,
                    odds_original=original,
                    url=WINAMAX_BOOST_URL,
                    starts_at=_parse_start(match),
                    raw_id=str(oid),
                )
            )
    logger.info("[winamax] %d boost(s) parsé(s) depuis PRELOADED_STATE", len(results))
    return results


# --------------------------------------------------------------------------- #
# Collecte : Playwright (récupère PRELOADED_STATE depuis le navigateur)        #
# --------------------------------------------------------------------------- #

_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)
# Réduit la détection headless (DataDome & co.)
_STEALTH_ARGS = [
    "--no-sandbox",
    "--disable-dev-shm-usage",
    "--disable-blink-features=AutomationControlled",
]


async def _fetch_preloaded_state(
    url: str,
    timeout_ms: int = 30000,
    storage_state: str | None = None,
) -> dict:
    """Charge la page dans un navigateur headless et extrait PRELOADED_STATE.

    Nécessite `pip install playwright` puis `playwright install chromium`
    (sur serveur : `playwright install --with-deps chromium`, besoin de root).
    Import local pour que l'adaptateur reste importable sans Playwright
    (le runner ne plante pas si la dépendance n'est pas installée).

    storage_state : chemin d'un JSON de cookies/localStorage exporté depuis un
    vrai navigateur ayant déjà passé le challenge WAF. Fortement recommandé en
    prod si DataDome bloque le headless « froid ».
    """
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, args=_STEALTH_ARGS)
        try:
            context = await browser.new_context(
                user_agent=_UA,
                locale="fr-FR",
                storage_state=storage_state,  # None = contexte vierge
            )
            page = await context.new_page()
            # NB : pas de "networkidle" — Winamax garde des connexions ouvertes
            # (live/polling), le réseau n'est jamais idle => faux timeout.
            # On charge le DOM puis on attend directement PRELOADED_STATE.
            await page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
            await page.wait_for_function(
                "() => window.PRELOADED_STATE && window.PRELOADED_STATE.matches",
                timeout=timeout_ms,
            )
            state = await page.evaluate("() => window.PRELOADED_STATE || null")
            if not state:
                raise RuntimeError("PRELOADED_STATE introuvable (challenge WAF ?)")
            return state
        finally:
            await browser.close()


class WinamaxAdapter(BookmakerAdapter):
    name = "winamax"
    display_name = "Winamax"

    async def fetch(self) -> list[BoostedOdd]:
        url = self.options.get("url", WINAMAX_BOOST_URL)
        storage_state = self.options.get("storage_state")  # optionnel, cf. config
        state = await _fetch_preloaded_state(url, storage_state=storage_state)
        return parse_preloaded_state(state)
