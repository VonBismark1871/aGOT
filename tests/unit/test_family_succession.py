"""Implementation Spec 024: automatic title succession by
male-preference cognatic primogeniture."""

from __future__ import annotations

from westeros_sim.domain.family.succession import HeirCandidate, resolve_heir
from westeros_sim.domain.time import GameDate

LAW = "male-preference_cognatic_primogeniture"


def _candidate(character_id: str, sex: str, year: int) -> HeirCandidate:
    return HeirCandidate(
        character_id=character_id, sex=sex, birth_date=GameDate(year=year, moon=1, day=1)
    )


def test_no_candidates_leaves_no_heir() -> None:
    assert resolve_heir(succession_law=LAW, candidates=[]) is None


def test_unknown_succession_law_never_resolves_an_heir() -> None:
    candidates = [_candidate("a", "male", 100)]
    assert resolve_heir(succession_law="conquest", candidates=candidates) is None
    assert resolve_heir(succession_law="designated_heir", candidates=candidates) is None
    assert resolve_heir(succession_law=None, candidates=candidates) is None


def test_single_candidate_inherits() -> None:
    candidates = [_candidate("a", "female", 100)]
    assert resolve_heir(succession_law=LAW, candidates=candidates) == "a"


def test_eldest_of_the_same_sex_inherits() -> None:
    candidates = [_candidate("elder", "male", 100), _candidate("younger", "male", 105)]
    assert resolve_heir(succession_law=LAW, candidates=candidates) == "elder"


def test_a_younger_male_takes_precedence_over_an_elder_female() -> None:
    candidates = [
        _candidate("elder_daughter", "female", 95),
        _candidate("younger_son", "male", 100),
    ]
    assert resolve_heir(succession_law=LAW, candidates=candidates) == "younger_son"


def test_eldest_daughter_inherits_when_there_is_no_son() -> None:
    candidates = [
        _candidate("elder_daughter", "female", 95),
        _candidate("younger_daughter", "female", 100),
    ]
    assert resolve_heir(succession_law=LAW, candidates=candidates) == "elder_daughter"
