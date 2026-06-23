"""Lance une collecte Winamax RÉELLE via Playwright (hors tests).

Prérequis (machine avec navigateur installable — local ou Lightsail) :
    pip install -r requirements.txt
    python -m playwright install chromium          # local
    sudo python -m playwright install --with-deps chromium   # serveur (root)

Usage :
    python scripts/run_winamax_live.py
    python scripts/run_winamax_live.py secrets/winamax_state.json   # avec cookies

Note : ne tourne PAS dans un sandbox sans root / sans libs X. C'est normal :
le code est validé hors-ligne sur capture réelle (cf. tests/adapters/).
"""

import asyncio
import sys
from pathlib import Path

# Permet de lancer le script depuis n'importe où (ajoute la racine du projet)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from adapters.winamax import _fetch_preloaded_state, parse_preloaded_state, WINAMAX_BOOST_URL


async def main() -> None:
    storage_state = sys.argv[1] if len(sys.argv) > 1 else None
    state = await _fetch_preloaded_state(WINAMAX_BOOST_URL, storage_state=storage_state)
    boosts = parse_preloaded_state(state)
    print(f"\n{len(boosts)} cote(s) boostée(s) Winamax\n")
    for o in boosts:
        pct = f"+{o.boost_pct}%" if o.boost_pct is not None else "?"
        print(f"  {o.event} — {o.selection} @ {o.odds_boosted} ({pct}, avant {o.odds_original})")


if __name__ == "__main__":
    asyncio.run(main())
