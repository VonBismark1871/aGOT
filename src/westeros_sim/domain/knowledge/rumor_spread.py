"""Rumor spread over the travel graph, hop by hop (docs/architecture.md
§16, Implementation Spec 024). The espionage analogue this mirrors is
`domain.intrigue.advance`/`domain.espionage.advance`: pure formulas here,
persistence and scheduling in `application.services.rumors`/`simulation.
rumors`.

Every hop degrades the rumor a little — gossip is a game of telephone,
not a fax — until `MAX_RUMOR_HOPS` caps how far it can travel from
wherever it started, so spread always terminates.
"""

from __future__ import annotations

MAX_RUMOR_HOPS = 3
SPREAD_CHANCE_PER_NEIGHBOR = 0.6
DISTORTION_INCREASE_PER_HOP = 0.15
CONFIDENCE_DECAY_PER_HOP = 0.1


def can_spread_further(spread_radius: int) -> bool:
    return spread_radius < MAX_RUMOR_HOPS


def resolve_spread_to_neighbor(*, random_roll: float) -> bool:
    """`random_roll` is drawn from `SimulationRNG`'s `"rumor"` stream by
    the caller (§8), once per candidate neighbor."""
    return random_roll < SPREAD_CHANCE_PER_NEIGHBOR


def spread_confidence(confidence: float) -> float:
    return max(0.0, confidence - CONFIDENCE_DECAY_PER_HOP)


def spread_distortion(distortion: float) -> float:
    return min(1.0, distortion + DISTORTION_INCREASE_PER_HOP)
