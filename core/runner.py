"""Orchestre la collecte concurrente de tous les adaptateurs actifs."""

from __future__ import annotations

import asyncio
import logging

from adapters.base import BookmakerAdapter
from core.models import BoostedOdd

logger = logging.getLogger(__name__)


async def collect(adapters: list[BookmakerAdapter]) -> list[BoostedOdd]:
    """Lance tous les adaptateurs en parallèle et agrège les résultats.

    Aucun adaptateur ne peut faire échouer la collecte globale
    (cf. BookmakerAdapter.safe_fetch).
    """
    if not adapters:
        logger.warning("Aucun adaptateur actif")
        return []
    results = await asyncio.gather(*(a.safe_fetch() for a in adapters))
    return [odd for batch in results for odd in batch]
