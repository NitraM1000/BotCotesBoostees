"""Modèle de données normalisé partagé par tous les adaptateurs.

Le core ne connaît QUE ce modèle. Aucun adaptateur ne doit exposer
de structure spécifique au bookmaker au-delà de cette frontière.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


def _now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(slots=True)
class BoostedOdd:
    """Une cote boostée normalisée, indépendante du bookmaker."""

    bookmaker: str                      # identifiant interne, ex "winamax"
    event: str                          # "PSG - OM"
    market: str                         # libellé du pari boosté
    selection: str                      # la sélection précise
    odds_boosted: float
    raw_id: str                         # id stable côté bookmaker -> dédup

    sport: str | None = None            # "football", "tennis"...
    odds_original: float | None = None
    url: str | None = None              # lien direct vers le boost
    starts_at: datetime | None = None
    fetched_at: datetime = field(default_factory=_now)

    @property
    def boost_pct(self) -> float | None:
        """Gain relatif vs cote d'origine, en %. None si non calculable."""
        if not self.odds_original or self.odds_original <= 0:
            return None
        return round((self.odds_boosted / self.odds_original - 1) * 100, 1)

    @property
    def key(self) -> tuple[str, str]:
        """Clé de déduplication stable."""
        return (self.bookmaker, self.raw_id)

    def to_dict(self) -> dict:
        return {
            "bookmaker": self.bookmaker,
            "event": self.event,
            "sport": self.sport,
            "market": self.market,
            "selection": self.selection,
            "odds_boosted": self.odds_boosted,
            "odds_original": self.odds_original,
            "boost_pct": self.boost_pct,
            "url": self.url,
            "starts_at": self.starts_at.isoformat() if self.starts_at else None,
            "fetched_at": self.fetched_at.isoformat(),
            "raw_id": self.raw_id,
        }
