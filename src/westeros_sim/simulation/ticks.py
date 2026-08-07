"""The strategic tick (docs/architecture.md §86, Implementation Spec 014):
"Strategic tick. Например раз в 3 дня: important actors evaluate goals."
This is what makes the world keep moving when the player does nothing —
§86's own Definition of Done.

Four goal types are wired up (Spec 010 asked for "3-5"; Spec 014 shipped
the first, Spec 020 the rest):

- `"be_at"` (target_id a location): travel there if not already there,
  via `application.services.movement.start_travel` — the original one.
- `"improve_relationship"` (target_id a character): extend a simple
  goodwill offer (recognition only — no gold, title, marriage) to the
  target if their trust toward the sponsor isn't already past
  `RELATIONSHIP_GOAL_TRUST_THRESHOLD`, using the exact same
  `domain.diplomacy.evaluate_offer` formula and acceptance effects
  `make_diplomatic_offer` uses. Once trust clears the threshold, no more
  candidates are generated for that goal — same "stop trying once
  satisfied" shape `be_at` already has, no explicit "completed" status
  needed.
- `"eliminate_rival"` (target_id a character): sponsors an assassination
  plot (`application.services.intrigue.start_assassination_plot`, no
  named participants, no committed resources) against the target,
  unless one is already `"active"` — an NPC doesn't stack plots against
  the same person.
- `"raise_army"` (no target_id): raises one modest home-guard army for
  the character's own house, once — skipped once their house already
  has any army at all.

A character with no active goal of any of these types, or whose only
goals are already satisfied/unactionable, simply does nothing that
tick — correct, not a bug: not every actor needs to act every tick.

`important` vs `cheap` actors (§13: cheap actors can update weekly
instead) isn't implemented as a separate tier yet — every character with
at least one active goal is evaluated on the same 3-day cadence.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from westeros_sim.application.services.intrigue import start_assassination_plot
from westeros_sim.application.services.military import raise_army
from westeros_sim.application.services.movement import start_travel
from westeros_sim.application.services.relationships import (
    apply_relationship_change,
    get_relationship,
)
from westeros_sim.domain.diplomacy import OfferTerms, evaluate_offer
from westeros_sim.domain.errors import PreconditionError
from westeros_sim.domain.events import Event
from westeros_sim.domain.goals import CandidateAction, Goal, evaluate_candidate_actions
from westeros_sim.domain.military.model import ArmyComposition
from westeros_sim.domain.time import GameDate
from westeros_sim.persistence.clock import SqlAlchemyWorldClock
from westeros_sim.persistence.models.characters import CharacterRow, CharacterStateRow
from westeros_sim.persistence.models.goals import GoalRow
from westeros_sim.persistence.models.intrigue import PlotRow
from westeros_sim.persistence.models.military import ArmyRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction
from westeros_sim.simulation.intrigue import schedule_next_plot_tick
from westeros_sim.simulation.rng import RNGStream
from westeros_sim.simulation.scheduler import schedule_event

STRATEGIC_TICK_INTERVAL_DAYS = 3
RELATIONSHIP_GOAL_TRUST_THRESHOLD = 40.0
GOODWILL_TRUST_GAIN = 8.0
GOODWILL_RESPECT_GAIN = 5.0
HOME_GUARD_LEVIES = 300
HOME_GUARD_MEN_AT_ARMS = 50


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
    tx: SqlAlchemyWorldTransaction,
    character_ids: Sequence[str],
    *,
    diplomacy_stream: RNGStream,
) -> list[Event]:
    """Evaluate each character's active goals and act on the best
    candidate, if any. Returns every event created — the caller is
    responsible for appending them via `tx.append_event`, same as
    `advance_time` already does for `travel_arrival` — a character whose
    best action isn't actionable (already there, already busy, no route,
    a precondition the underlying command rejects) is silently skipped
    rather than failing the whole tick.

    `diplomacy_stream` is a `SimulationRNG` `"diplomacy"` stream opened
    once by the caller (`advance_time`) and reused across every tick in
    one `advance_time` call — never opened fresh here, which would reset
    its draw index and let two different NPCs' goodwill offers collide
    on the same roll (§8)."""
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

        candidates = _build_candidates(tx, character_id, state, goals)
        if not candidates:
            continue

        ranked = evaluate_candidate_actions(character_id, goals, candidates)
        best = ranked[0]
        if best.score <= 0:
            continue

        try:
            event = _act_on(
                tx, character_id=character_id, action_type=best.type,
                diplomacy_stream=diplomacy_stream,
            )
        except PreconditionError:
            continue
        if event is not None:
            events.append(event)

    return events


def _build_candidates(
    tx: SqlAlchemyWorldTransaction, character_id: str, state: CharacterStateRow, goals: list[Goal]
) -> list[CandidateAction]:
    session = tx.session
    candidates: list[CandidateAction] = []

    for goal in goals:
        if goal.type == "be_at":
            if goal.target_id is not None and goal.target_id != state.location_id:
                candidates.append(
                    CandidateAction(
                        type=f"travel_to_{goal.target_id}", goal_contributions={goal.id: 1.0}
                    )
                )
        elif goal.type == "improve_relationship":
            if goal.target_id is None:
                continue
            relationship = get_relationship(tx, goal.target_id, character_id)
            trust = relationship.trust if relationship else 0.0
            if trust < RELATIONSHIP_GOAL_TRUST_THRESHOLD:
                candidates.append(
                    CandidateAction(
                        type=f"improve_relationship_with_{goal.target_id}",
                        goal_contributions={goal.id: 1.0},
                    )
                )
        elif goal.type == "eliminate_rival":
            if goal.target_id is None:
                continue
            existing_plot = session.execute(
                select(PlotRow).where(
                    PlotRow.sponsor_id == character_id,
                    PlotRow.target_id == goal.target_id,
                    PlotRow.status == "active",
                )
            ).scalars().first()
            if existing_plot is None:
                candidates.append(
                    CandidateAction(
                        type=f"eliminate_{goal.target_id}", goal_contributions={goal.id: 1.0}
                    )
                )
        elif goal.type == "raise_army":
            character = session.get(CharacterRow, character_id)
            if character is None or character.house_id is None:
                continue
            existing_army = session.execute(
                select(ArmyRow).where(ArmyRow.owner_house_id == character.house_id)
            ).scalars().first()
            if existing_army is None:
                candidates.append(
                    CandidateAction(type="raise_army_for_self", goal_contributions={goal.id: 1.0})
                )

    return candidates


def _act_on(
    tx: SqlAlchemyWorldTransaction,
    *,
    character_id: str,
    action_type: str,
    diplomacy_stream: RNGStream,
) -> Event | None:
    if action_type.startswith("travel_to_"):
        destination_id = action_type.removeprefix("travel_to_")
        return start_travel(tx, actor_id=character_id, destination_id=destination_id)

    if action_type.startswith("improve_relationship_with_"):
        target_id = action_type.removeprefix("improve_relationship_with_")
        return _attempt_goodwill_offer(
            tx, sponsor_id=character_id, target_id=target_id, stream=diplomacy_stream
        )

    if action_type.startswith("eliminate_"):
        target_id = action_type.removeprefix("eliminate_")
        return _start_rival_plot(tx, sponsor_id=character_id, target_id=target_id)

    if action_type == "raise_army_for_self":
        return _raise_home_guard(tx, character_id)

    return None  # pragma: no cover - defensive, every candidate type above is handled


def _attempt_goodwill_offer(
    tx: SqlAlchemyWorldTransaction, *, sponsor_id: str, target_id: str, stream: RNGStream
) -> None:
    """A no-strings goodwill gesture — `recognition` only, no gold or
    title, unlike the player's `make_diplomatic_offer`. Uses the exact
    same persuasion formula and acceptance effects (`GOODWILL_TRUST_
    GAIN`/`GOODWILL_RESPECT_GAIN` match `make_diplomatic_offer`'s own
    `ACCEPTANCE_TRUST_GAIN`/`ACCEPTANCE_RESPECT_GAIN`, kept as separate
    constants here rather than imported, since `application.commands.
    diplomacy` importing back from `simulation` — as `advance_time`
    already does — would make importing either module first a circular
    import depending on ordering; see `simulation/__init__.py`'s own
    note on the same hazard).

    Appends its own events and returns `None` rather than handing one
    back for `advance_time`'s trailing `append_event` loop to append a
    second time — `apply_relationship_change` needs the agreement event
    already flushed (its `RelationshipChangeRow.event_id` FK), so this
    function has to call `tx.append_event` itself before that point, and
    a second append of the same id would violate the events table's
    primary key. A background NPC-to-NPC pleasantry not being surfaced
    in this tick's `observations` is also the right call either way —
    same reasoning `monthly_upkeep`/`strategic_tick` already use for not
    being `until_interruption`-worthy by default: the player didn't ask
    to see every NPC's every gesture."""
    session = tx.session
    terms = OfferTerms(recognition=True)
    relationship = get_relationship(tx, target_id, sponsor_id)
    trust = relationship.trust if relationship else 0.0
    respect = relationship.respect if relationship else 0.0
    resentment = relationship.resentment if relationship else 0.0

    random_roll = stream.uniform(-10.0, 10.0)
    evaluation = evaluate_offer(
        terms, trust=trust, respect=respect, resentment=resentment, random_roll=random_roll
    )

    clock = SqlAlchemyWorldClock(session)
    occurred_on = clock.current_date
    offer_event = Event(
        id=f"evt_{uuid.uuid4().hex}",
        type="diplomatic_offer",
        occurred_on=occurred_on,
        actor_ids=(sponsor_id, target_id),
        payload={"terms": terms.model_dump(), "persuasion_score": evaluation.persuasion_score},
    )
    tx.append_event(offer_event)

    if not evaluation.accepted:
        tx.append_event(
            Event(
                id=f"evt_{uuid.uuid4().hex}",
                type="diplomatic_offer_rejected",
                occurred_on=occurred_on,
                actor_ids=(sponsor_id, target_id),
                payload={"persuasion_score": evaluation.persuasion_score},
            )
        )
        return

    agreement_event = Event(
        id=f"evt_{uuid.uuid4().hex}",
        type="diplomatic_agreement",
        occurred_on=occurred_on,
        actor_ids=(sponsor_id, target_id),
        payload={"terms": terms.model_dump(), "persuasion_score": evaluation.persuasion_score},
    )
    tx.append_event(agreement_event)
    apply_relationship_change(
        tx, source_event=agreement_event, subject_id=target_id, object_id=sponsor_id,
        dimension="trust", delta=GOODWILL_TRUST_GAIN,
        reason=f"Accepted a goodwill gesture from {sponsor_id}.",
    )
    apply_relationship_change(
        tx, source_event=agreement_event, subject_id=target_id, object_id=sponsor_id,
        dimension="respect", delta=GOODWILL_RESPECT_GAIN,
        reason=f"Accepted a goodwill gesture from {sponsor_id}.",
    )


def _start_rival_plot(
    tx: SqlAlchemyWorldTransaction, *, sponsor_id: str, target_id: str
) -> Event:
    plot_id = f"plot_{uuid.uuid4().hex}"
    event = start_assassination_plot(
        tx, plot_id=plot_id, sponsor_id=sponsor_id, target_id=target_id,
        participant_ids=(), resources=0.0,
    )
    clock = SqlAlchemyWorldClock(tx.session)
    schedule_next_plot_tick(tx.session, after=clock.current_date, plot_id=plot_id)
    return event


def _raise_home_guard(tx: SqlAlchemyWorldTransaction, character_id: str) -> Event | None:
    session = tx.session
    character = session.get(CharacterRow, character_id)
    state = session.get(CharacterStateRow, character_id)
    if (
        character is None
        or character.house_id is None
        or state is None
        or state.location_id is None
    ):
        return None
    return raise_army(
        tx,
        army_id=f"army_{character_id}_home_guard",
        owner_house_id=character.house_id,
        commander_character_id=character_id,
        location_id=state.location_id,
        composition=ArmyComposition(levies=HOME_GUARD_LEVIES, men_at_arms=HOME_GUARD_MEN_AT_ARMS),
    )
