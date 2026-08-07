"""Supply consumption and fatigue over time (docs/architecture.md §34's
`supplies`/`fatigue` fields, Implementation Spec 016).

An army marching without resupply grows tired and hungry; both erode
`domain.military.model.effective_power` without needing a full logistics
network (supply lines, foraging, sieges starving a garrison — all future
work) to exist yet. Pure functions, applied to an `ArmyRow`'s fields by
`application.services.military`, the same split every other domain
module here follows.
"""

from __future__ import annotations

SUPPLY_CONSUMPTION_PER_MARCH_DAY = 0.05
FATIGUE_GAIN_PER_MARCH_DAY = 0.04
FATIGUE_RECOVERY_PER_REST_DAY = 0.1
STARVATION_MORALE_PENALTY_PER_DAY = 0.03
"""Morale lost per day an army spends with `supplies` already at 0 —
zero once there's anything left to eat, so a well-supplied march never
triggers it."""


def consume_supplies(supplies: float, days: int) -> float:
    return max(0.0, supplies - SUPPLY_CONSUMPTION_PER_MARCH_DAY * days)


def gain_fatigue(fatigue: float, days: int) -> float:
    return min(1.0, fatigue + FATIGUE_GAIN_PER_MARCH_DAY * days)


def recover_fatigue(fatigue: float, days: int) -> float:
    return max(0.0, fatigue - FATIGUE_RECOVERY_PER_REST_DAY * days)


def starvation_morale_penalty(supplies_before_march: float, days: int) -> float:
    """How much morale a march of `days` costs an army that started with
    `supplies_before_march` already exhausted. `0.0` whenever there was
    still something to eat at the start — this only fires for an army
    that marches while already starving, not one that runs out partway."""
    if supplies_before_march > 0.0:
        return 0.0
    return STARVATION_MORALE_PENALTY_PER_DAY * days
