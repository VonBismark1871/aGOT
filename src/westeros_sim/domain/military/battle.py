"""Deterministic battle resolution (docs/architecture.md §35).

Two sides' `domain.military.model.effective_power` (already folded with
each side's dragon bonus, fortification bonus, surprise bonus by the
caller) plus a `SimulationRNG`-drawn roll decide the winner; casualties,
morale swings, and whether the loser routs all follow from how lopsided
the fight turned out to be, not from the roll directly — the roll only
nudges *who* wins a close fight, the same shape as
`domain.diplomacy.evaluation.evaluate_offer`'s persuasion score. Claude
never picks a winner (§35: "Claude описывает бой после результата. Он не
определяет победителя.") — it only narrates whatever this returns.

Terrain, weather, and fortifications (§35's own input list) are folded
into `attacker_power`/`defender_power` by whoever calls this — sieges,
which would give fortifications a real mechanic instead of a flat bonus,
are explicitly a later spec (§95).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Side = Literal["attacker", "defender"]

BASE_CASUALTY_FRACTION = 0.05
"""Losses either side takes from fighting at all, win or lose, in a
dead-even fight."""
MAX_ADDITIONAL_LOSER_CASUALTIES = 0.35
"""How much worse the losing side's casualties get on top of the base,
at the most lopsided possible fight."""
ROUT_THRESHOLD = 0.65
"""How far the adjusted power ratio must sit from an even 0.5 before the
loser breaks and routs outright, rather than withdrawing in order."""
MORALE_WIN_GAIN = 0.15
MORALE_LOSS_BASE_PENALTY = 0.25
MORALE_LOSS_MARGIN_PENALTY = 0.2
"""Additional morale lost by the loser, scaled by how lopsided the fight was."""


@dataclass(frozen=True)
class BattleResult:
    winner: Side
    power_ratio: float
    """`attacker_power / (attacker_power + defender_power)`, before the random roll."""
    attacker_casualty_fraction: float
    defender_casualty_fraction: float
    attacker_morale_change: float
    defender_morale_change: float
    loser_routed: bool
    """True if the losing side's rout threshold was crossed — a future
    system may use this to actually flee the army rather than hold the
    field; Spec 016 only reports it."""


def resolve_battle(
    *, attacker_power: float, defender_power: float, random_roll: float
) -> BattleResult:
    """`random_roll` is drawn from `SimulationRNG`'s `"battle"` stream by
    the caller (§8), in `[-0.15, 0.15]` — enough to flip a genuinely
    close fight, never enough to make a rout beat an overwhelming
    force."""
    if attacker_power < 0.0 or defender_power < 0.0:
        raise ValueError("power must be non-negative")
    if attacker_power == 0.0 and defender_power == 0.0:
        raise ValueError("at least one side must have positive power")

    power_ratio = attacker_power / (attacker_power + defender_power)
    adjusted_ratio = min(1.0, max(0.0, power_ratio + random_roll))
    attacker_wins = adjusted_ratio >= 0.5
    winner: Side = "attacker" if attacker_wins else "defender"

    margin = abs(adjusted_ratio - 0.5) * 2.0  # 0.0 (even fight) .. 1.0 (total mismatch)
    winner_casualty_fraction = BASE_CASUALTY_FRACTION * (1.0 - margin)
    loser_casualty_fraction = BASE_CASUALTY_FRACTION + MAX_ADDITIONAL_LOSER_CASUALTIES * margin
    loser_routed = margin >= ROUT_THRESHOLD

    if attacker_wins:
        attacker_casualty_fraction = winner_casualty_fraction
        defender_casualty_fraction = loser_casualty_fraction
    else:
        attacker_casualty_fraction = loser_casualty_fraction
        defender_casualty_fraction = winner_casualty_fraction

    loser_morale_change = -(MORALE_LOSS_BASE_PENALTY + MORALE_LOSS_MARGIN_PENALTY * margin)
    attacker_morale_change = MORALE_WIN_GAIN if attacker_wins else loser_morale_change
    defender_morale_change = loser_morale_change if attacker_wins else MORALE_WIN_GAIN

    return BattleResult(
        winner=winner,
        power_ratio=power_ratio,
        attacker_casualty_fraction=attacker_casualty_fraction,
        defender_casualty_fraction=defender_casualty_fraction,
        attacker_morale_change=attacker_morale_change,
        defender_morale_change=defender_morale_change,
        loser_routed=loser_routed,
    )
