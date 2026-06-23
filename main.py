"""Point d'entrée : boucle continue de collecte + diffusion.

Cycle : collecte tous les adaptateurs actifs -> ne garde que les NOUVEAUX
boosts (dédup via le store) -> diffuse via les publishers activés -> attend
POLL_INTERVAL secondes -> recommence.

Au tout premier lancement (pas de state.json), on amorce le store SANS rien
publier, pour ne pas spammer tout le catalogue existant d'un coup.

Usage :
    python main.py

Config :
    config/bookmakers.yaml   -> bookmakers activés
    .env                     -> secrets publishers + POLL_INTERVAL (cf. .env.example)
"""

from __future__ import annotations

import asyncio
import logging
import os
from pathlib import Path

import yaml

from core.registry import load_adapters
from core.runner import collect
from core.store import Store
from publishers import load_publishers

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s | %(message)s",
)
logger = logging.getLogger("main")

ROOT = Path(__file__).parent
CONFIG_PATH = ROOT / "config" / "bookmakers.yaml"


def _load_env(path: Path = ROOT / ".env") -> None:
    """Charge .env dans os.environ (parser minimal, zéro dépendance)."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))


def load_config() -> dict:
    return yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8")) or {}


async def run_loop() -> None:
    _load_env()
    interval = int(os.getenv("POLL_INTERVAL", "300"))
    config = load_config()
    adapters = load_adapters(config)
    publishers = load_publishers()
    store = Store(ROOT / "state.json")
    first_run = not store.existed

    logger.info(
        "Démarrage — %d adaptateur(s), %d publisher(s), intervalle %ds%s",
        len(adapters), len(publishers), interval,
        " (1er run : amorçage silencieux)" if first_run else "",
    )

    while True:
        odds = await collect(adapters)
        fresh = store.diff_new(odds)

        if first_run:
            logger.info("Amorçage : %d boost(s) enregistré(s), aucun envoi", len(odds))
            first_run = False
        elif fresh:
            logger.info("%d nouveau(x) boost(s) -> diffusion", len(fresh))
            for o in fresh:
                pct = f"+{o.boost_pct}%" if o.boost_pct is not None else "?"
                print(f"  [{o.bookmaker}] {o.event} — {o.selection} @ {o.odds_boosted} ({pct})")
            await asyncio.gather(*(p.safe_publish(fresh) for p in publishers))
        else:
            logger.info("Rien de neuf (%d boost(s) au total)", len(odds))

        await asyncio.sleep(interval)


if __name__ == "__main__":
    try:
        asyncio.run(run_loop())
    except KeyboardInterrupt:
        logger.info("Arrêt demandé. Bye 👋")
