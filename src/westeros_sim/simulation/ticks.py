"""The strategic tick (docs/architecture.md §86, Implementation Spec 014):
"Strategic tick. Например раз в 3 дня: important actors evaluate goals."
This is what makes the world keep moving when the player does nothing —
§86's own Definition of Done.

Only one autonomous action type is wired up right now: a `"be_at"` goal
(§12) makes a character try to travel to `target_id` if that's the
evaluator's top-scoring candidate and they're not already there or
already busy. That's deliberately narrow — Spec 010 asked for "3-5 action
types" and this is the first of them; more (supporting a faction,
avoiding a rival, ...) get added once the systems they'd act through
exist. A character with no active `"be_at"` goal, or who's already at
their target, simply does nothing that tick — which is correct, not a
bug: not every actor needs to act every tick.

`important` vs `cheap` actors (§13: cheap actors can update weekly
instead) isn't implemented as a separate tier yet — every character with
at least one active goal is evaluated on the same 3-day cadence. Splitting
that into two tiers is a straightforward follow-up once there's a reason
to (e.g. a roster large enough that evaluating everyone every 3 days is
actually expensive).
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from westeros_sim.application.services.movement import start_travel
from westeros_sim.domain.errors import PreconditionError
from westeros_sim.domain.events import Event
from westeros_sim.domain.goals import CandidateAction, Goal, evaluate_candidate_actions
from westeros_sim.domain.time import GameDate
from westeros_sim.persistence.models.characters import CharacterStateRow
from westeros_sim.persistence.models.goals import GoalRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction
from westeros_sim.simulation.scheduler import schedule_event

STRATEGIC_TICK_INTERVAL_DAYS = 3


def schedule_next_strategic_tick(
    session: Session, *, after: GameDate, character_ids: Sequence[str]
) -> None:
    schedule_event(
        session,
        id=f"tick_{uuid.uuid4().hex}",
        execute_at=after.add_days(STRATEGIC_TICK_INTERVAL_DAYS),
        type="strategic_tick",
        payload={"character_ids": list(character_ids)},
    )


def run_strategic_tick(
    tx: SqlAlchemyWorldTransaction, character_ids: Sequence[str]
) -> list[Event]:
    """Evaluate each character's active goals and act on the best
    candidate, if any. Returns every event created — the caller is
    responsible for appending them via `tx.append_event`, same as
    `advance_time` already does for `travel_arrival` — a character whose
    best action isn't actionable (already there, already busy, no route)
    is silently skipped rather than failing the whole tick."""
    session = tx.session
    events: list[Event] = []

    for character_id in character_ids:
        state = session.get(CharacterStateRow, character_id)
        if state is None or not state.alive or state.current_activity is not None:
            continue

        goal_rows = session.execute(
            select(GoalRow).where(
                GoalRow.character_id == character_id, GoalRow.status == "active"
            )
        ).scalars().all()
        if not goal_rows:
            continue

        goals = [
            Goal(
                id=row.id,
                character_id=row.character_id,
                type=row.type,
                target_id=row.target_id,
                priority=row.priority,
                utility=row.utility,
            )
            for row in goal_rows
        ]

        candidates = [
            CandidateAction(type=f"travel_to_{goal.target_id}", goal_contributions={goal.id: 1.0})
            for goal in goals
            if goal.type == "be_at" and goal.target_id is not None
            and goal.target_id != state.location_id
        ]
        if not candidates:
            continue

        ranked = evaluate_candidate_actions(character_id, goals, candidates)
        best = ranked[0]
        if best.score <= 0:
            continue

        destination_id = best.type.removeprefix("travel_to_")
        try:
            event = start_travel(tx, actor_id=character_id, destination_id=destination_id)
        except PreconditionError:
            continue
        events.append(event)

    return events
