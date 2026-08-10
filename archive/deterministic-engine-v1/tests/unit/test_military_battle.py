"""Implementation Spec 016: the deterministic battle resolver
(docs/architecture.md §35). Same inputs, same roll, same result, always —
Claude never gets to pick a winner."""

from __future__ import annotations

import pytest

from westeros_sim.domain.military.battle import resolve_battle, resolve_commander_capture


def test_equal_powers_and_zero_roll_favors_the_attacker() -> None:
    result = resolve_battle(attacker_power=100.0, defender_power=100.0, random_roll=0.0)
    assert result.winner == "attacker"
    assert result.power_ratio == 0.5


def test_overwhelming_attacker_wins_regardless_of_a_small_roll() -> None:
    result = resolve_battle(attacker_power=1000.0, defender_power=10.0, random_roll=-0.1)
    assert result.winner == "attacker"
    assert result.loser_routed is True


def test_a_close_fight_can_be_flipped_by_the_roll() -> None:
    without_roll = resolve_battle(attacker_power=110.0, defender_power=100.0, random_roll=0.0)
    with_negative_roll = resolve_battle(
        attacker_power=110.0, defender_power=100.0, random_roll=-0.15
    )
    assert without_roll.winner == "attacker"
    assert with_negative_roll.winner == "defender"


def test_winner_takes_fewer_casualties_than_the_loser() -> None:
    result = resolve_battle(attacker_power=200.0, defender_power=50.0, random_roll=0.0)
    assert result.winner == "attacker"
    assert result.attacker_casualty_fraction < result.defender_casualty_fraction


def test_even_a_dead_even_fight_produces_some_casualties_on_both_sides() -> None:
    result = resolve_battle(attacker_power=100.0, defender_power=100.0, random_roll=0.0)
    assert result.attacker_casualty_fraction > 0.0
    assert result.defender_casualty_fraction > 0.0


def test_winner_gains_morale_loser_loses_it() -> None:
    result = resolve_battle(attacker_power=200.0, defender_power=50.0, random_roll=0.0)
    assert result.attacker_morale_change > 0.0
    assert result.defender_morale_change < 0.0


def test_a_close_fight_does_not_rout_the_loser() -> None:
    result = resolve_battle(attacker_power=105.0, defender_power=100.0, random_roll=0.0)
    assert result.loser_routed is False


def test_zero_power_on_both_sides_is_rejected() -> None:
    with pytest.raises(ValueError, match="positive power"):
        resolve_battle(attacker_power=0.0, defender_power=0.0, random_roll=0.0)


def test_negative_power_is_rejected() -> None:
    with pytest.raises(ValueError, match="non-negative"):
        resolve_battle(attacker_power=-10.0, defender_power=50.0, random_roll=0.0)


def test_defender_can_win_a_battle_with_zero_attacker_power() -> None:
    result = resolve_battle(attacker_power=0.0, defender_power=50.0, random_roll=0.0)
    assert result.winner == "defender"


def test_a_lopsided_battle_reports_a_margin_close_to_one() -> None:
    result = resolve_battle(attacker_power=1000.0, defender_power=10.0, random_roll=0.0)
    assert result.margin > 0.9


def test_an_even_battle_reports_a_margin_of_zero() -> None:
    result = resolve_battle(attacker_power=100.0, defender_power=100.0, random_roll=0.0)
    assert result.margin == 0.0


def test_commander_capture_is_impossible_without_a_rout() -> None:
    assert resolve_commander_capture(loser_routed=False, margin=1.0, random_roll=0.0) is False


def test_commander_capture_can_happen_after_a_rout() -> None:
    assert resolve_commander_capture(loser_routed=True, margin=1.0, random_roll=0.0) is True


def test_commander_capture_is_not_certain_after_a_rout() -> None:
    assert resolve_commander_capture(loser_routed=True, margin=1.0, random_roll=0.99) is False


def test_commander_capture_chance_grows_with_margin() -> None:
    low_margin_capture = resolve_commander_capture(loser_routed=True, margin=0.0, random_roll=0.5)
    high_margin_capture = resolve_commander_capture(
        loser_routed=True, margin=1.0, random_roll=0.5
    )
    assert low_margin_capture is False
    assert high_margin_capture is True
