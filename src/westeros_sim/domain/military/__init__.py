"""Armies, supply, dragons-in-battle, the battle resolver, and sieges
(docs/architecture.md §34-§36, Implementation Spec 016, sieges added
Spec 022).
"""

from westeros_sim.domain.military.battle import (
    BattleResult,
    resolve_battle,
    resolve_commander_capture,
)
from westeros_sim.domain.military.dragons import Dragon, apply_battle_wound, combat_power_bonus
from westeros_sim.domain.military.model import TROOP_TYPES, ArmyComposition, effective_power
from westeros_sim.domain.military.siege import (
    SiegeTickResult,
    advance_siege,
    fortification_strength,
)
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
    "SiegeTickResult",
    "advance_siege",
    "apply_battle_wound",
    "combat_power_bonus",
    "consume_supplies",
    "effective_power",
    "fortification_strength",
    "gain_fatigue",
    "recover_fatigue",
    "resolve_battle",
    "resolve_commander_capture",
    "starvation_morale_penalty",
]
