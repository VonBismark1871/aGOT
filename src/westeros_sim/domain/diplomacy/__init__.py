"""Diplomacy (docs/architecture.md §30-§32, Implementation Spec 013):
offers are proposals, not direct relationship edits (§30) — acceptance is
a deterministic function of the offer's own value plus context, never an
arbitrary LLM decision (§32).
"""

from westeros_sim.domain.diplomacy.evaluation import (
    ACCEPTANCE_THRESHOLD,
    OfferEvaluation,
    evaluate_offer,
    proposal_utility,
)
from westeros_sim.domain.diplomacy.model import OfferTerms

__all__ = [
    "ACCEPTANCE_THRESHOLD",
    "OfferEvaluation",
    "OfferTerms",
    "evaluate_offer",
    "proposal_utility",
]
