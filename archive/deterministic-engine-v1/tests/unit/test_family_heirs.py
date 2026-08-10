"""Implementation Spec 024: conception chance, sex, and name generation
for a married couple's child."""

from __future__ import annotations

from westeros_sim.domain.family.heirs import (
    CONCEPTION_CHANCE_PER_TICK,
    FEMALE_GIVEN_NAMES,
    MALE_GIVEN_NAMES,
    pick_given_name,
    resolve_child_sex,
    resolve_conception,
    surname_for_house,
)


def test_resolve_conception_below_threshold_succeeds() -> None:
    assert resolve_conception(random_roll=0.0) is True


def test_resolve_conception_at_or_above_threshold_fails() -> None:
    assert resolve_conception(random_roll=CONCEPTION_CHANCE_PER_TICK) is False
    assert resolve_conception(random_roll=0.99) is False


def test_resolve_child_sex_is_deterministic_from_the_roll() -> None:
    assert resolve_child_sex(random_roll=0.0) == "male"
    assert resolve_child_sex(random_roll=0.99) == "female"


def test_pick_given_name_stays_within_the_matching_pool() -> None:
    for roll in (0.0, 0.25, 0.5, 0.75, 0.99):
        assert pick_given_name(sex="male", random_roll=roll) in MALE_GIVEN_NAMES
        assert pick_given_name(sex="female", random_roll=roll) in FEMALE_GIVEN_NAMES


def test_pick_given_name_roll_of_one_does_not_index_out_of_range() -> None:
    assert pick_given_name(sex="male", random_roll=1.0) in MALE_GIVEN_NAMES


def test_surname_for_house_titlecases_the_house_id() -> None:
    assert surname_for_house("house_targaryen") == "Targaryen"
    assert surname_for_house("house_lannister") == "Lannister"


def test_surname_for_house_none_is_none() -> None:
    assert surname_for_house(None) is None
