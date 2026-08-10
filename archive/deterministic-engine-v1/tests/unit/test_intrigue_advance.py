"""Implementation Spec 018: advancing a plot by one tick — exposure is
checked before progress, and progress alone isn't the same as success."""

from __future__ import annotations

from westeros_sim.domain.intrigue.advance import (
    MAX_EXPOSURE_CHANCE_PER_TICK,
    advance_plot,
    exposure_chance,
)


def test_high_secrecy_still_has_a_nonzero_exposure_chance() -> None:
    assert exposure_chance(1.0) > 0.0


def test_low_secrecy_caps_at_the_max_exposure_chance() -> None:
    assert exposure_chance(0.0) == MAX_EXPOSURE_CHANCE_PER_TICK


def test_a_low_roll_exposes_the_plot_regardless_of_progress() -> None:
    result = advance_plot(secrecy=0.1, progress=0.9, random_roll=0.0)
    assert result.exposed is True
    assert result.new_progress == 0.9  # unchanged — exposure stops progress cold
    assert result.completed is False


def test_a_high_roll_advances_progress_without_exposure() -> None:
    result = advance_plot(secrecy=0.5, progress=0.0, random_roll=0.999)
    assert result.exposed is False
    assert result.new_progress > 0.0


def test_progress_caps_at_one_and_marks_completed() -> None:
    result = advance_plot(secrecy=0.5, progress=0.95, random_roll=0.999)
    assert result.new_progress == 1.0
    assert result.completed is True


def test_reaching_full_progress_is_completed_not_automatically_successful() -> None:
    """§37: completion only means the plot is ready for a final attempt —
    `resolution.resolve_assassination_attempt` decides whether it works."""
    result = advance_plot(secrecy=0.9, progress=0.85, random_roll=0.999)
    assert result.completed is True
    assert result.exposed is False
