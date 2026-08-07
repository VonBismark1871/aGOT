"""NPC goals (docs/architecture.md §12) and the deterministic
candidate-action evaluator (§13, Implementation Spec 010).

Wiring this into an actual scheduled tick — "every 3 days, important
actors evaluate goals" — is Implementation Spec 014.
"""

from westeros_sim.domain.goals.evaluator import (
    CandidateAction,
    ScoredAction,
    evaluate_candidate_actions,
)
from westeros_sim.domain.goals.model import Goal, GoalStatus, GoalVisibility

__all__ = [
    "CandidateAction",
    "Goal",
    "GoalStatus",
    "GoalVisibility",
    "ScoredAction",
    "evaluate_candidate_actions",
]
