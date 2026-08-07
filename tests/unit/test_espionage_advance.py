"""Implementation Spec 019: advancing a spy mission by one tick — same
shape as intrigue's plot tick, tuned differently (riskier per tick,
resolves faster)."""

from __future__ import annotations

from westeros_sim.domain.espionage.advance import (
    MAX_EXPOSURE_CHANCE_PER_TICK,
    advance_mission,
    exposure_chance,
)


def test_high_secrecy_still_has_a_nonzero_exposure_chance() -> None:
    assert exposure_chance(1.0) > 0.0


def test_low_secrecy_caps_at_the_max_exposure_chance() -> None:
    assert exposure_chance(0.0) == MAX_EXPOSURE_CHANCE_PER_TICK


def test_a_low_roll_exposes_the_mission_regardless_of_progress() -> None:
    result = advance_mission(secrecy=0.1, progress=0.9, random_roll=0.0)
    assert result.exposed is True
    assert result.new_progress == 0.9
    assert result.completed is False


def test_a_high_roll_advances_progress_without_exposure() -> None:
    result = advance_mission(secrecy=0.5, progress=0.0, random_roll=0.999)
    assert result.exposed is False
    assert result.new_progress > 0.0


def test_progress_caps_at_one_and_marks_completed() -> None:
    result = advance_mission(secrecy=0.5, progress=0.9, random_roll=0.999)
    assert result.new_progress == 1.0
    assert result.completed is True
