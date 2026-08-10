"""Implementation Spec 022: siege progress formulas."""

from __future__ import annotations

from westeros_sim.domain.military.siege import (
    DEFAULT_FORTIFICATION_STRENGTH,
    FORTIFICATION_STRENGTH,
    advance_siege,
    fortification_strength,
)


def test_fortification_strength_looks_up_known_types() -> None:
    assert fortification_strength("castle") == FORTIFICATION_STRENGTH["castle"]
    assert fortification_strength("town") == FORTIFICATION_STRENGTH["town"]


def test_fortification_strength_falls_back_for_unknown_types() -> None:
    assert fortification_strength("swamp") == DEFAULT_FORTIFICATION_STRENGTH


def test_advance_siege_makes_progress_against_a_weaker_fortification() -> None:
    result = advance_siege(progress=0.0, besieger_power=1000.0, fortification=100.0)
    assert 0.0 < result.new_progress < 1.0
    assert result.captured is False


def test_advance_siege_makes_less_progress_against_a_stronger_fortification() -> None:
    weak_fort = advance_siege(progress=0.0, besieger_power=500.0, fortification=50.0)
    strong_fort = advance_siege(progress=0.0, besieger_power=500.0, fortification=500.0)
    assert weak_fort.new_progress > strong_fort.new_progress


def test_advance_siege_caps_progress_at_one_and_reports_captured() -> None:
    result = advance_siege(progress=0.95, besieger_power=1000.0, fortification=10.0)
    assert result.new_progress == 1.0
    assert result.captured is True


def test_advance_siege_with_zero_power_makes_no_progress() -> None:
    result = advance_siege(progress=0.5, besieger_power=0.0, fortification=100.0)
    assert result.new_progress == 0.5
    assert result.captured is False
