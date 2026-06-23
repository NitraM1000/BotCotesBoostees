"""Découverte et chargement des adaptateurs.

Ajouter un bookmaker = déposer un fichier `adapters/<nom>.py` exposant une
sous-classe de BookmakerAdapter avec `name = "<nom>"`, puis l'activer dans
`config/bookmakers.yaml`. Aucun autre code à toucher.
"""

from __future__ import annotations

import importlib
import inspect
import logging
import pkgutil

import adapters
from adapters.base import BookmakerAdapter

logger = logging.getLogger(__name__)


def _discover() -> dict[str, type[BookmakerAdapter]]:
    """Scanne le package `adapters` et indexe les classes par `name`."""
    found: dict[str, type[BookmakerAdapter]] = {}
    for mod in pkgutil.iter_modules(adapters.__path__):
        if mod.name == "base":
            continue
        module = importlib.import_module(f"adapters.{mod.name}")
        for _, obj in inspect.getmembers(module, inspect.isclass):
            if (
                issubclass(obj, BookmakerAdapter)
                and obj is not BookmakerAdapter
                and getattr(obj, "name", "")
            ):
                found[obj.name] = obj
    return found


def load_adapters(config: dict) -> list[BookmakerAdapter]:
    """Instancie les adaptateurs activés dans la config.

    `config` = contenu de bookmakers.yaml :
        bookmakers:
          winamax: {enabled: true, ...options}
          betclic: {enabled: false}
    """
    available = _discover()
    instances: list[BookmakerAdapter] = []
    for name, settings in (config.get("bookmakers") or {}).items():
        settings = settings or {}
        if not settings.get("enabled", False):
            continue
        cls = available.get(name)
        if cls is None:
            logger.warning("Bookmaker '%s' activé mais aucun adaptateur trouvé", name)
            continue
        options = {k: v for k, v in settings.items() if k != "enabled"}
        instances.append(cls(**options))
        logger.info("Adaptateur chargé : %s", name)
    return instances
