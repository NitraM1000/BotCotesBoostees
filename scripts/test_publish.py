"""Test de réception : collecte les boosts Winamax en live et les DIFFUSE
immédiatement (sans dédup), pour vérifier que Discord/Telegram sont bien câblés.

À n'utiliser que pour le setup — le vrai flux passe par main.py (avec dédup).

Usage :
    python scripts/test_publish.py          # tous les boosts
    python scripts/test_publish.py 1        # seulement le 1er (test rapide)
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from adapters.winamax import WinamaxAdapter
from main import _load_env
from publishers import load_publishers


async def main() -> None:
    _load_env()
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else None

    boosts = await WinamaxAdapter().fetch()
    if limit:
        boosts = boosts[:limit]
    print(f"{len(boosts)} boost(s) à diffuser…")

    publishers = load_publishers()
    if not publishers:
        print("⚠️ Aucun publisher : remplis .env (DISCORD_WEBHOOK_URL / TELEGRAM_*)")
        return

    await asyncio.gather(*(p.safe_publish(boosts) for p in publishers))
    print("Envoyé ✅ — vérifie Discord / Telegram")


if __name__ == "__main__":
    asyncio.run(main())
