"""Implementation Spec 016: supply consumption, fatigue, and the
starvation morale penalty an army pays for marching with nothing left
to eat."""

from __future__ import annotations

from westeros_sim.domain.military.supply import (
    consume_supplies,
    gain_fatigue,
    recover_fatigue,
    starvation_morale_penalty,
)


def test_consume_supplies_never_goes_below_zero() -> None:
    assert consume_supplies(0.05, days=10) == 0.0


def test_consume_supplies_reduces_by_the_daily_rate() -> None:
    assert consume_supplies(1.0, days=1) == 0.95


def test_gain_fatigue_never_exceeds_one() -> None:
    assert gain_fatigue(0.99, days=10) == 1.0


def test_recover_fatigue_never_goes_below_zero() -> None:
    assert recover_fatigue(0.01, days=10) == 0.0


def test_starvation_penalty_is_zero_while_supplies_remain() -> None:
    assert starvation_morale_penalty(0.2, days=5) == 0.0


def test_starvation_penalty_accrues_once_supplies_are_exhausted() -> None:
    assert starvation_morale_penalty(0.0, days=3) > 0.0
