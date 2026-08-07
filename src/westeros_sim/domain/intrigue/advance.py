"""Advancing a plot by one tick (docs/architecture.md §37's `progress`/
`exposure_risk`). Every tick checks exposure *before* progress — a plot
that's about to succeed can still be caught at the last moment, same as
any earlier tick. `random_roll` is supplied by the caller (drawn from
`SimulationRNG`'s `"intrigue"` stream, §8) — this module never generates
randomness itself, same convention as `domain.diplomacy.evaluation` and
`domain.military.battle`.
"""

from __future__ import annotations

from dataclasses import dataclass

PROGRESS_PER_TICK = 0.2
BASE_EXPOSURE_CHANCE_PER_TICK = 0.05
MAX_EXPOSURE_CHANCE_PER_TICK = 0.35


def exposure_chance(secrecy: float) -> float:
    """Lower secrecy means a higher chance of exposure each tick — at
    `secrecy=1.0` this floors at the base chance (a plot is never
    perfectly safe); at `secrecy=0.0` it caps at `MAX_EXPOSURE_CHANCE_
    PER_TICK` (bad luck can still spare a reckless plot for a while)."""
    return BASE_EXPOSURE_CHANCE_PER_TICK + (1.0 - secrecy) * (
        MAX_EXPOSURE_CHANCE_PER_TICK - BASE_EXPOSURE_CHANCE_PER_TICK
    )


@dataclass(frozen=True)
class PlotAdvanceResult:
    new_progress: float
    exposed: bool
    completed: bool
    """`progress` reached 1.0 without being exposed first — the plot is
    ready for a final assassination attempt (`resolution.py`), not that
    the target is already dead."""


def advance_plot(*, secrecy: float, progress: float, random_roll: float) -> PlotAdvanceResult:
    if random_roll < exposure_chance(secrecy):
        return PlotAdvanceResult(new_progress=progress, exposed=True, completed=False)

    new_progress = min(1.0, progress + PROGRESS_PER_TICK)
    return PlotAdvanceResult(
        new_progress=new_progress, exposed=False, completed=new_progress >= 1.0
    )
