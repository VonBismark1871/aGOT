"""Dragons as a battle multiplier, not a flat army-strength bonus
(docs/architecture.md §36: "Дракон — не просто +500 army strength").

Only the combat side of §36's list (morale, reconnaissance, sieges,
naval combat, battlefield control, terror, diplomacy) lands in Spec
016 — reconnaissance, sieges, naval combat, and diplomacy dragon effects
each wait on the system that would use them, same "document the gap,
don't fake it" approach as `domain.diplomacy.model.OfferTerms`.
"""

from __future__ import annotations

import pydantic

WOUND_CHANCE_WHEN_LOSING = 0.3
"""A dragon on the losing side of a battle it fought in has this
probability of taking a wound (§36's "risks"). A winning dragon never
does — Spec 016 doesn't model stray scorpion fire against a triumphant
dragon."""
MAX_WOUND_SEVERITY = 0.35
"""The worst a single battle wound can do to `health`, at the unluckiest
possible roll."""


class Dragon(pydantic.BaseModel):
    model_config = pydantic.ConfigDict(frozen=True)

    id: str
    name: str
    rider_character_id: str | None = None
    combat_power: float = pydantic.Field(ge=0.0)
    health: float = pydantic.Field(default=1.0, ge=0.0, le=1.0)
    bond: float = pydantic.Field(default=1.0, ge=0.0, le=1.0)
    experience: float = pydantic.Field(default=0.0, ge=0.0, le=1.0)


def combat_power_bonus(dragon: Dragon) -> float:
    """The power `domain.military.model.effective_power` adds for this
    dragon fighting alongside an army. A riderless dragon contributes
    nothing — dragons in this system only fight bonded to a rider
    (§36's "bond"), not as loose weapons. A wounded or poorly-bonded
    dragon still helps, just less; experience compounds both."""
    if dragon.rider_character_id is None:
        return 0.0
    return (
        dragon.combat_power
        * dragon.health
        * (0.4 + 0.6 * dragon.bond)
        * (0.6 + 0.4 * dragon.experience)
    )


def apply_battle_wound(dragon: Dragon, *, side_lost: bool, random_roll: float) -> Dragon:
    """`random_roll` is drawn from `SimulationRNG`'s `"battle"` stream by
    the caller (§8), uniform in `[0, 1)`. A winning dragon (`side_lost`
    False) is always returned unchanged. A losing dragon is wounded only
    if `random_roll` falls under `WOUND_CHANCE_WHEN_LOSING`; severity
    scales with how low the roll was, so a roll of `0.0` is the worst
    possible wound and a roll just under the threshold barely grazes."""
    if not side_lost or random_roll >= WOUND_CHANCE_WHEN_LOSING:
        return dragon
    severity = MAX_WOUND_SEVERITY * (1.0 - random_roll / WOUND_CHANCE_WHEN_LOSING)
    return dragon.model_copy(update={"health": max(0.0, dragon.health - severity)})
