"""Test du parser Winamax sur fixture RÉELLE (aucun réseau, aucun navigateur).

La fixture `fixtures/winamax_boosts.json` est un extrait (3 boosts) d'un
PRELOADED_STATE réel capturé sur la page Cotes boostées (sport 100000).
"""

import json
from pathlib import Path

from adapters.winamax import parse_preloaded_state

FIXTURE = Path(__file__).parent / "fixtures" / "winamax_boosts.json"


def _load():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def test_parses_real_boosts():
    odds = parse_preloaded_state(_load())
    assert len(odds) == 3
    for o in odds:
        assert o.bookmaker == "winamax"
        assert o.sport == "100000"
        assert o.odds_boosted > 1.0
        assert o.odds_original is not None
        assert o.boost_pct is not None and o.boost_pct > 0  # boost réel
        assert "Cote Boostée" not in o.event  # préfixe nettoyé
        assert o.selection and o.selection != "?"
        assert o.raw_id


def test_no_boost_section_returns_empty():
    # un state sans match sous le sport boosts -> []
    assert parse_preloaded_state({"matches": {"1": {"sportId": 1}}}) == []


if __name__ == "__main__":
    test_parses_real_boosts()
    test_no_boost_section_returns_empty()
    for o in parse_preloaded_state(_load()):
        print(f"{o.event} — {o.selection} @ {o.odds_boosted} (+{o.boost_pct}%)")
    print("OK — parser Winamax validé sur données réelles")
