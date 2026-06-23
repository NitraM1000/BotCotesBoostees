"""Contrat commun à tous les adaptateurs de bookmaker.

Règle d'or : toute la complexité spécifique (auth, headers, parsing, JS)
reste confinée ici, dans la sous-classe. Le core ne voit que `fetch()`.
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod

from core.models import BoostedOdd

logger = logging.getLogger(__name__)


class BookmakerAdapter(ABC):
    """Interface unique implémentée par chaque bookmaker.

    Un adaptateur ne lève jamais d'exception au runner : il logge et
    renvoie [] en cas d'échec, pour qu'un bookmaker cassé n'arrête pas
    les autres. C'est `safe_fetch()` qui garantit ce contrat.
    """

    name: str = ""          # identifiant interne, ex "winamax"
    display_name: str = ""  # affichage, ex "Winamax"

    def __init__(self, **options) -> None:
        # options viennent de config/bookmakers.yaml (par bookmaker)
        self.options = options

    @abstractmethod
    async def fetch(self) -> list[BoostedOdd]:
        """Retourne les cotes boostées courantes, normalisées."""
        raise NotImplementedError

    async def safe_fetch(self) -> list[BoostedOdd]:
        """Enveloppe `fetch()` : ne propage jamais d'erreur au runner."""
        try:
            odds = await self.fetch()
            logger.info("[%s] %d boost(s) récupéré(s)", self.name, len(odds))
            return odds
        except Exception:  # noqa: BLE001 - un bookmaker cassé ne casse pas le reste
            logger.exception("[%s] échec de la collecte", self.name)
            return []
