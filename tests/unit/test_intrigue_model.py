"""Implementation Spec 018: `initial_secrecy` — more conspirators, less
secrecy, but never below the floor."""

from __future__ import annotations

from westeros_sim.domain.intrigue.model import MIN_SECRECY, initial_secrecy


def test_a_lone_sponsor_has_the_highest_secrecy() -> None:
    assert initial_secrecy(0) > initial_secrecy(1) > initial_secrecy(2)


def test_secrecy_never_drops_below_the_floor() -> None:
    assert initial_secrecy(100) == MIN_SECRECY
