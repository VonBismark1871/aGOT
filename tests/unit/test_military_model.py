"""Implementation Spec 016: army composition power and the
morale/fatigue/supply/cohesion multipliers `effective_power` applies."""

from __future__ import annotations

from westeros_sim.domain.military.model import ArmyComposition, effective_power


def test_total_manpower_sums_every_troop_type() -> None:
    composition = ArmyComposition(levies=100, men_at_arms=50, knights=10)
    assert composition.total_manpower() == 160


def test_empty_composition_has_zero_power() -> None:
    assert ArmyComposition().base_power() == 0.0


def test_knights_are_worth_more_than_levies_of_equal_number() -> None:
    levies = ArmyComposition(levies=100)
    knights = ArmyComposition(knights=100)
    assert knights.base_power() > levies.base_power()


def test_negative_troop_counts_are_rejected() -> None:
    import pydantic
    import pytest

    with pytest.raises(pydantic.ValidationError):
        ArmyComposition(levies=-1)


def test_effective_power_at_full_morale_supply_cohesion_no_fatigue_is_base_power() -> None:
    composition = ArmyComposition(men_at_arms=100)
    power = effective_power(composition, morale=1.0, fatigue=0.0, supplies=1.0, cohesion=1.0)
    assert power == composition.base_power()


def test_effective_power_degrades_with_low_morale_fatigue_supply_cohesion() -> None:
    composition = ArmyComposition(men_at_arms=100)
    full = effective_power(composition, morale=1.0, fatigue=0.0, supplies=1.0, cohesion=1.0)
    degraded = effective_power(composition, morale=0.0, fatigue=1.0, supplies=0.0, cohesion=0.0)
    assert 0.0 < degraded < full


def test_effective_power_never_hits_zero_even_at_the_worst_state() -> None:
    composition = ArmyComposition(levies=1)
    power = effective_power(composition, morale=0.0, fatigue=1.0, supplies=0.0, cohesion=0.0)
    assert power > 0.0


def test_dragon_power_bonus_adds_on_top() -> None:
    composition = ArmyComposition(men_at_arms=100)
    without_dragon = effective_power(
        composition, morale=1.0, fatigue=0.0, supplies=1.0, cohesion=1.0
    )
    with_dragon = effective_power(
        composition, morale=1.0, fatigue=0.0, supplies=1.0, cohesion=1.0, dragon_power_bonus=50.0
    )
    assert with_dragon == without_dragon + 50.0
