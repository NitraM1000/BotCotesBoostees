"""Ajoute la racine du projet au sys.path pour les tests (imports core/adapters)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
