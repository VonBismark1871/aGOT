"""Army composition and combat power (docs/architecture.md §34-§35,
Implementation Spec 016).

`ArmyComposition` mirrors `ArmyRow`'s six troop-count columns exactly —
this module doesn't duplicate an army's persisted state into a second
domain object (the `apply_relationship_change`/`evaluate_offer` pattern:
formulas live here, state lives in the row, the caller reads the row's
fields straight into the formula).
"""

from __future__ import annotations

import pydantic

TROOP_TYPES: tuple[str, ...] = (
    "levies",
    "men_at_arms",
    "knights",
    "archers",
    "cavalry",
    "mercenaries",
)

TROOP_POWER_WEIGHTS: dict[str, float] = {
    "levies": 0.6,
    "men_at_arms": 1.0,
    "knights": 2.5,
    "archers": 0.9,
    "cavalry": 1.8,
    "mercenaries": 1.1,
}
"""Combat value per soldier, by type. Not §34's "individual soldier
objects" (explicitly ruled out) — just enough differentiation that a
levy-heavy army and a knight-heavy army of equal manpower aren't
identical in a fight."""


class ArmyComposition(pydantic.BaseModel):
    model_config = pydantic.ConfigDict(frozen=True)

    levies: int = pydantic.Field(default=0, ge=0)
    men_at_arms: int = pydantic.Field(default=0, ge=0)
    knights: int = pydantic.Field(default=0, ge=0)
    archers: int = pydantic.Field(default=0, ge=0)
    cavalry: int = pydantic.Field(default=0, ge=0)
    mercenaries: int = pydantic.Field(default=0, ge=0)

    def total_manpower(self) -> int:
        return sum(getattr(self, troop_type) for troop_type in TROOP_TYPES)

    def base_power(self) -> float:
        return sum(
            getattr(self, troop_type) * TROOP_POWER_WEIGHTS[troop_type]
            for troop_type in TROOP_TYPES
        )


def effective_power(
    composition: ArmyComposition,
    *,
    morale: float,
    fatigue: float,
    supplies: float,
    cohesion: float,
    dragon_power_bonus: float = 0.0,
) -> float:
    """§35's battle inputs (composition, morale, fatigue, supply,
    numbers) collapsed into one figure a battle resolver can compare
    across two sides. Every multiplier keeps a floor so a routed,
    starving army is weaker but never worth literally zero — it can
    still inflict some casualties on its way off the field."""
    morale_multiplier = 0.5 + 0.5 * morale
    fatigue_multiplier = 1.0 - 0.5 * fatigue
    supply_multiplier = 0.3 + 0.7 * supplies
    cohesion_multiplier = 0.5 + 0.5 * cohesion
    return (
        composition.base_power()
        * morale_multiplier
        * fatigue_multiplier
        * supply_multiplier
        * cohesion_multiplier
        + dragon_power_bonus
    )
