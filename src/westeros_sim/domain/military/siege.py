"""Siege progress (docs/architecture.md §34-§36, explicitly deferred at
Spec 016, now Implementation Spec 022).

A siege targets a location whose field has already been cleared of enemy
armies (that's `engage_battle`'s job, not this one) but which is still
controlled by a hostile house — the castle itself resists, worn down by
the besieging army's own effective combat power against a flat per-type
fortification figure. There's no separate garrison entity (§34 never
asked for individual soldier objects, and a location-level fortification
number is exactly the kind of abstraction that principle calls for) — a
`"castle"` simply holds out longer than a `"town"`.

Deterministic, no RNG stream: given a besieger's power and a location's
fortification, how much a siege progresses in one tick isn't a coin
flip the way a battle's winner or an assassination attempt is (§8 only
requires `SimulationRNG` for *consequential* randomness) — it's a
formula, same as `effective_power` itself.
"""

from __future__ import annotations

import pydantic

FORTIFICATION_STRENGTH: dict[str, float] = {
    "castle": 400.0,
    "town": 120.0,
    "ruin": 20.0,
}
DEFAULT_FORTIFICATION_STRENGTH = 60.0
"""Any location `type` not listed above (§25's `type` field is free-form
until a fuller lore schema fixes it) — a middling value, weaker than a
castle, sturdier than a ruin."""

SIEGE_BASE_PROGRESS_PER_TICK = 0.18
SIEGE_BREAK_MORALE_THRESHOLD = 0.2
"""A besieging army whose morale falls to/below this while still sieging
gives up on its own — the siege breaks without anyone having to force it,
same "a routed army isn't worth literally zero, but it isn't fighting
either" spirit as `effective_power`'s multiplier floors."""


def fortification_strength(location_type: str) -> float:
    return FORTIFICATION_STRENGTH.get(location_type, DEFAULT_FORTIFICATION_STRENGTH)


class SiegeTickResult(pydantic.BaseModel):
    model_config = pydantic.ConfigDict(frozen=True)

    new_progress: float
    captured: bool


def advance_siege(
    *, progress: float, besieger_power: float, fortification: float
) -> SiegeTickResult:
    """`progress`/`new_progress` are 0.0-1.0; `captured` is `new_progress
    >= 1.0`. A besieger with zero effective power (routed, starving, no
    soldiers left) makes no progress at all rather than dividing by
    zero."""
    if besieger_power <= 0.0:
        ratio = 0.0
    else:
        ratio = besieger_power / (besieger_power + fortification)
    new_progress = min(1.0, progress + SIEGE_BASE_PROGRESS_PER_TICK * ratio)
    return SiegeTickResult(new_progress=new_progress, captured=new_progress >= 1.0)
