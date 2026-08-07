"""Resolving a completed plot's final assassination attempt
(docs/architecture.md §37: "Убийство является возможным финалом
цепочки" — a possible ending, not a guaranteed one, even once `progress`
reaches 1.0). `random_roll` is supplied by the caller (`SimulationRNG`'s
`"intrigue"` stream, §8), same convention as every other resolver here.
"""

from __future__ import annotations

BASE_SUCCESS_CHANCE = 0.6
TARGET_DEFENSE_REDUCTION = 0.5
"""How much a fully-defended target (`target_defense=1.0`) cuts the base
success chance — no bodyguard/fortification system exists yet (§37
doesn't specify one), so callers pass a flat baseline until one does."""


def resolve_assassination_attempt(*, target_defense: float, random_roll: float) -> bool:
    """`True` if the target dies. `target_defense` in `[0.0, 1.0]`."""
    chance = BASE_SUCCESS_CHANCE * (1.0 - TARGET_DEFENSE_REDUCTION * target_defense)
    return random_roll < chance
