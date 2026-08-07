"""Advancing a spy mission by one tick (docs/architecture.md §38) — the
espionage analogue of `domain.intrigue.advance`, tuned differently:
spying is riskier per tick than a slow-building assassination plot, but
resolves faster once underway. `random_roll` is supplied by the caller
(drawn from `SimulationRNG`'s `"espionage"` stream, §8), same convention
as every other resolver here.
"""

from __future__ import annotations

from dataclasses import dataclass

PROGRESS_PER_TICK = 0.25
BASE_EXPOSURE_CHANCE_PER_TICK = 0.08
MAX_EXPOSURE_CHANCE_PER_TICK = 0.4


def exposure_chance(secrecy: float) -> float:
    return BASE_EXPOSURE_CHANCE_PER_TICK + (1.0 - secrecy) * (
        MAX_EXPOSURE_CHANCE_PER_TICK - BASE_EXPOSURE_CHANCE_PER_TICK
    )


@dataclass(frozen=True)
class MissionAdvanceResult:
    new_progress: float
    exposed: bool
    completed: bool


def advance_mission(*, secrecy: float, progress: float, random_roll: float) -> MissionAdvanceResult:
    if random_roll < exposure_chance(secrecy):
        return MissionAdvanceResult(new_progress=progress, exposed=True, completed=False)

    new_progress = min(1.0, progress + PROGRESS_PER_TICK)
    return MissionAdvanceResult(
        new_progress=new_progress, exposed=False, completed=new_progress >= 1.0
    )
