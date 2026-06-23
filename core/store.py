"""Persistance légère + déduplication.

Détecte, à chaque cycle, les boosts NOUVEAUX / ENCORE PRÉSENTS / DISPARUS
via la clé (bookmaker, raw_id). Objectif : ne notifier que les nouveaux.

Implémentation : fichier JSON (suffisant au départ, cf. CLAUDE.md §6).
Remplaçable par SQLite plus tard sans changer l'interface.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from core.models import BoostedOdd

logger = logging.getLogger(__name__)


class Store:
    def __init__(self, path: str | Path = "state.json") -> None:
        self.path = Path(path)
        self.existed = self.path.exists()  # False au tout premier lancement
        self._seen: set[str] = self._load()

    def _load(self) -> set[str]:
        if not self.path.exists():
            return set()
        try:
            return set(json.loads(self.path.read_text(encoding="utf-8")))
        except Exception:  # noqa: BLE001
            logger.warning("État illisible (%s), on repart de zéro", self.path)
            return set()

    def _save(self) -> None:
        self.path.write_text(
            json.dumps(sorted(self._seen), ensure_ascii=False, indent=0),
            encoding="utf-8",
        )

    @staticmethod
    def _k(odd: BoostedOdd) -> str:
        return f"{odd.bookmaker}:{odd.raw_id}"

    def diff_new(self, odds: list[BoostedOdd]) -> list[BoostedOdd]:
        """Renvoie uniquement les boosts jamais vus, et met à jour l'état.

        L'état est remplacé par l'ensemble courant : un boost disparu puis
        réapparu sera renotifié (comportement voulu — c'est un nouveau boost).
        """
        current = {self._k(o): o for o in odds}
        fresh = [o for k, o in current.items() if k not in self._seen]
        self._seen = set(current.keys())
        self._save()
        return fresh
