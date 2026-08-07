"""Implementation Spec 016: dragon combat contribution and battle wound
risk — §36's "not just +500 army strength, but also risks"."""

from __future__ import annotations

from westeros_sim.domain.military.dragons import Dragon, apply_battle_wound, combat_power_bonus


def _dragon(**overrides) -> Dragon:
    defaults = dict(
        id="vermax",
        name="Vermax",
        rider_character_id="jacaerys_velaryon",
        combat_power=100.0,
        health=1.0,
        bond=1.0,
        experience=1.0,
    )
    defaults.update(overrides)
    return Dragon.model_validate(defaults)


def test_riderless_dragon_contributes_nothing() -> None:
    dragon = _dragon(rider_character_id=None)
    assert combat_power_bonus(dragon) == 0.0


def test_full_health_bond_and_experience_gives_maximum_bonus() -> None:
    dragon = _dragon()
    assert combat_power_bonus(dragon) == dragon.combat_power


def test_wounded_dragon_contributes_less() -> None:
    healthy = _dragon()
    wounded = _dragon(health=0.5)
    assert combat_power_bonus(wounded) < combat_power_bonus(healthy)


def test_poorly_bonded_dragon_still_contributes_something() -> None:
    dragon = _dragon(bond=0.0, experience=0.0)
    assert combat_power_bonus(dragon) > 0.0


def test_winning_dragon_is_never_wounded() -> None:
    dragon = _dragon()
    result = apply_battle_wound(dragon, side_lost=False, random_roll=0.0)
    assert result.health == dragon.health


def test_losing_dragon_can_escape_unwounded_on_a_high_roll() -> None:
    dragon = _dragon()
    result = apply_battle_wound(dragon, side_lost=True, random_roll=0.9)
    assert result.health == dragon.health


def test_losing_dragon_takes_maximum_wound_on_the_worst_roll() -> None:
    dragon = _dragon()
    result = apply_battle_wound(dragon, side_lost=True, random_roll=0.0)
    assert result.health == dragon.health - 0.35


def test_wound_severity_scales_with_the_roll() -> None:
    dragon = _dragon()
    bad_roll = apply_battle_wound(dragon, side_lost=True, random_roll=0.05)
    mild_roll = apply_battle_wound(dragon, side_lost=True, random_roll=0.25)
    assert bad_roll.health < mild_roll.health


def test_wound_never_drops_health_below_zero() -> None:
    dragon = _dragon(health=0.1)
    result = apply_battle_wound(dragon, side_lost=True, random_roll=0.0)
    assert result.health == 0.0
