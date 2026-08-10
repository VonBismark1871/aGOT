"""The deterministic candidate-action evaluator
(docs/architecture.md §13's Tier 1: "candidate actions → utility scoring →
constraints → best action").

Reproduces §13's own worked example almost exactly (see
`tests/unit/test_goals_evaluator.py`): four candidate actions
(`SUPPORT_JACE`, `REMAIN_NEUTRAL`, `SUPPORT_DAEMON`, `DEFECT_TO_GREENS`)
scored 72/51/39/11 by weighting each goal's `priority * utility` against
how much a candidate action would advance it.

This module does not decide *when* an NPC re-evaluates — that's the
strategic tick (Implementation Spec 014). It only answers "given these
goals and these options, which one wins, and why" — the "why" being the
whole point: `ScoredAction.contributions` is a goal-by-goal breakdown, not
just a final number, because §92 asks the engine to be able to explain
itself from real data, not a black box.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from westeros_sim.domain.goals.model import Goal


@dataclass(frozen=True)
class CandidateAction:
    type: str
    goal_contributions: Mapping[str, float]
    """goal id -> how much taking this action would advance that goal,
    typically in [-1, 1]. A goal absent here, or not `active`, or not
    belonging to the evaluated character, contributes nothing."""


@dataclass(frozen=True)
class ScoredAction:
    type: str
    score: float
    contributions: Mapping[str, float]
    """goal id -> this action's weighted contribution from that goal,
    i.e. `goal.priority * goal.utility * candidate.goal_contributions[goal.id]`."""


def evaluate_candidate_actions(
    character_id: str,
    goals: Sequence[Goal],
    candidates: Sequence[CandidateAction],
) -> list[ScoredAction]:
    """Score every candidate for `character_id`'s active goals, sorted by
    score descending (ties keep the input order — `sorted` is stable)."""
    active_goals = {
        goal.id: goal
        for goal in goals
        if goal.character_id == character_id and goal.status == "active"
    }

    scored: list[ScoredAction] = []
    for candidate in candidates:
        contributions: dict[str, float] = {}
        for goal_id, delta in candidate.goal_contributions.items():
            goal = active_goals.get(goal_id)
            if goal is None:
                continue
            contributions[goal_id] = goal.priority * goal.utility * delta
        scored.append(
            ScoredAction(
                type=candidate.type,
                score=sum(contributions.values()),
                contributions=contributions,
            )
        )

    return sorted(scored, key=lambda s: s.score, reverse=True)
