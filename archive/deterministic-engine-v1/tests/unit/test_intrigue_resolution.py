"""Implementation Spec 018: the final assassination-attempt roll — a
completed plot (progress=1.0) still isn't a guaranteed kill."""

from __future__ import annotations

from westeros_sim.domain.intrigue.resolution import resolve_assassination_attempt


def test_an_undefended_target_can_still_survive_a_bad_roll() -> None:
    assert resolve_assassination_attempt(target_defense=0.0, random_roll=0.99) is False


def test_a_good_roll_against_an_undefended_target_succeeds() -> None:
    assert resolve_assassination_attempt(target_defense=0.0, random_roll=0.0) is True


def test_a_well_defended_target_is_harder_to_kill() -> None:
    roll = 0.4
    assert resolve_assassination_attempt(target_defense=0.0, random_roll=roll) is True
    assert resolve_assassination_attempt(target_defense=1.0, random_roll=roll) is False
