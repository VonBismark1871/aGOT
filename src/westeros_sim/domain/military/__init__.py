"""Armies, supply, dragons-in-battle, and the battle resolver
(docs/architecture.md §34-§36, Implementation Spec 016). Sieges are
explicitly deferred to a later spec (§95: "Sieges затем отдельным
spec") — nothing here models a fortification being worn down over time,
only a flat defender bonus a future siege system can replace.
"""

from westeros_sim.domain.military.battle import BattleResult, resolve_battle
from westeros_sim.domain.military.dragons import Dragon, apply_battle_wound, combat_power_bonus
from westeros_sim.domain.military.model import TROOP_TYPES, ArmyComposition, effective_power
from westeros_sim.domain.military.supply import (
    consume_supplies,
    gain_fatigue,
    recover_fatigue,
    starvation_morale_penalty,
)

__all__ = [
    "TROOP_TYPES",
    "ArmyComposition",
    "BattleResult",
    "Dragon",
    "apply_battle_wound",
    "combat_power_bonus",
    "consume_supplies",
    "effective_power",
    "gain_fatigue",
    "recover_fatigue",
    "resolve_battle",
    "starvation_morale_penalty",
]
