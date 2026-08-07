"""Implementation Spec 024: rumor spread formulas — hop cap, per-neighbor
spread chance, and the confidence/distortion decay each hop applies."""

from __future__ import annotations

from westeros_sim.domain.knowledge.rumor_spread import (
    MAX_RUMOR_HOPS,
    SPREAD_CHANCE_PER_NEIGHBOR,
    can_spread_further,
    resolve_spread_to_neighbor,
    spread_confidence,
    spread_distortion,
)


def test_can_spread_further_below_the_cap() -> None:
    assert can_spread_further(0) is True
    assert can_spread_further(MAX_RUMOR_HOPS - 1) is True


def test_cannot_spread_further_at_or_beyond_the_cap() -> None:
    assert can_spread_further(MAX_RUMOR_HOPS) is False
    assert can_spread_further(MAX_RUMOR_HOPS + 1) is False


def test_resolve_spread_to_neighbor_below_threshold_succeeds() -> None:
    assert resolve_spread_to_neighbor(random_roll=0.0) is True


def test_resolve_spread_to_neighbor_at_or_above_threshold_fails() -> None:
    assert resolve_spread_to_neighbor(random_roll=SPREAD_CHANCE_PER_NEIGHBOR) is False
    assert resolve_spread_to_neighbor(random_roll=0.99) is False


def test_spread_confidence_decays_but_floors_at_zero() -> None:
    assert 0.0 < spread_confidence(0.5) < 0.5
    assert spread_confidence(0.0) == 0.0


def test_spread_distortion_increases_but_caps_at_one() -> None:
    assert 0.5 < spread_distortion(0.5) < 1.0
    assert spread_distortion(1.0) == 1.0
