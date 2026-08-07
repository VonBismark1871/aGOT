"""Deterministic offer acceptance (docs/architecture.md §32).

`evaluate_offer` implements §32's formula verbatim:

    persuasion_score =
        rhetorical_ability + trust + respect + leverage + proposal_utility
        + contextual_pressure - ideological_resistance - resentment
        + deterministic_random

`random_roll` is supplied by the caller (drawn from `SimulationRNG`'s
`"diplomacy"` stream, §8's own example) — this module never generates
randomness itself. A high roll still can't buy an empty offer acceptance
(§32: "Корлис не отдаст Дрифтмарк просто из-за critical success") —
`OfferTerms.is_empty()` is checked before the score even matters.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from westeros_sim.domain.diplomacy.model import OfferTerms

ACCEPTANCE_THRESHOLD = 50.0


@dataclass(frozen=True)
class OfferEvaluation:
    accepted: bool
    persuasion_score: float
    breakdown: Mapping[str, float]


def proposal_utility(terms: OfferTerms) -> float:
    """How valuable the offer looks on its own terms, independent of who's
    asking. Deliberately simple weights — recognition and non-aggression
    are flat political value; gold's contribution diminishes and is
    capped, so no sum of gold alone can substitute for an impossible ask.
    Marriage outweighs everything else here — it's the single most
    consequential dynastic offer this system models."""
    utility = 0.0
    if terms.recognition:
        utility += 20.0
    if terms.non_aggression:
        utility += 10.0
    utility += min(terms.gold_promised, 500.0) / 10.0
    if terms.title_offered is not None:
        utility += 55.0
    if terms.marriage_offered:
        utility += 60.0
    if terms.betrothal_offered:
        utility += 25.0
    if terms.hostage_offered is not None:
        utility += 18.0
    if terms.military_support_pledged:
        utility += 20.0
    if terms.fleet_support_pledged:
        utility += 15.0
    if terms.prisoner_released is not None:
        utility += 22.0
    return utility


def evaluate_offer(
    terms: OfferTerms,
    *,
    trust: float,
    respect: float,
    resentment: float,
    random_roll: float,
    rhetorical_ability: float = 0.0,
    leverage: float = 0.0,
    contextual_pressure: float = 0.0,
    ideological_resistance: float = 0.0,
    threshold: float = ACCEPTANCE_THRESHOLD,
) -> OfferEvaluation:
    if terms.is_empty():
        return OfferEvaluation(
            accepted=False, persuasion_score=0.0, breakdown={"empty_offer": 0.0}
        )

    breakdown = {
        "rhetorical_ability": rhetorical_ability,
        "trust": trust,
        "respect": respect,
        "leverage": leverage,
        "proposal_utility": proposal_utility(terms),
        "contextual_pressure": contextual_pressure,
        "ideological_resistance": -ideological_resistance,
        "resentment": -resentment,
        "random_roll": random_roll,
    }
    score = sum(breakdown.values())
    return OfferEvaluation(
        accepted=score >= threshold, persuasion_score=score, breakdown=breakdown
    )
