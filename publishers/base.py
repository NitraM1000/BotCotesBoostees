"""Contrat commun aux publishers (diffusion des boosts).

Un publisher ne sait jamais d'où vient une cote : il reçoit des BoostedOdd
normalisés et les diffuse. Symétrique de BookmakerAdapter côté collecte.
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod

from core.models import BoostedOdd

logger = logging.getLogger(__name__)


class Publisher(ABC):
    name: str = ""

    @abstractmethod
    async def publish(self, odds: list[BoostedOdd]) -> None:
        """Diffuse une liste de boosts (déjà filtrés : seulement les nouveaux)."""
        raise NotImplementedError

    async def safe_publish(self, odds: list[BoostedOdd]) -> None:
        """Ne propage jamais d'erreur : un publisher cassé n'arrête pas le reste."""
        if not odds:
            return
        try:
            await self.publish(odds)
            logger.info("[%s] %d boost(s) diffusé(s)", self.name, len(odds))
        except Exception:  # noqa: BLE001
            logger.exception("[%s] échec de la diffusion", self.name)
