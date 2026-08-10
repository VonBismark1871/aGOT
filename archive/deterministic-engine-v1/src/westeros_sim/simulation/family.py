"""Progressing a marriage by one family tick (docs/architecture.md §31,
Implementation Spec 024) — marriage's first mechanical consequence
beyond the bare record `application.services.marriages.create_marriage`
already writes. Scheduled once when a marriage (not a mere betrothal) is
created (`application.commands.diplomacy.MakeDiplomaticOfferHandler`),
self-rescheduling — like `simulation.ticks`'s strategic tick, not a
plot's single-resolution shape — for as long as both spouses stay alive
and married.
"""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from westeros_sim.application.services.family import conceive_child
from westeros_sim.domain.events import Event
from westeros_sim.domain.family.heirs import resolve_child_sex, resolve_conception
from westeros_sim.domain.time import GameDate
from westeros_sim.persistence.models.characters import CharacterRow, CharacterStateRow
from westeros_sim.persistence.models.marriages import MarriageRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction
from westeros_sim.simulation.rng import RNGStream
from westeros_sim.simulation.scheduler import schedule_event

FAMILY_TICK_INTERVAL_DAYS = 90


def schedule_next_family_tick(session: Session, *, after: GameDate, marriage_id: str) -> None:
    schedule_event(
        session,
        id=f"familytick_{uuid.uuid4().hex}",
        execute_at=after.add_days(FAMILY_TICK_INTERVAL_DAYS),
        type="family_tick",
        payload={"marriage_id": marriage_id},
    )


def run_family_tick(
    tx: SqlAlchemyWorldTransaction,
    marriage_id: str,
    *,
    stream: RNGStream,
    occurred_on: GameDate,
) -> tuple[list[Event], bool]:
    """Returns `(events, still_married)` — the caller reschedules the
    next tick only if `still_married`, same "only reschedule while still
    relevant" shape `plot_tick`/`mission_tick`/`siege_tick` already use.
    `stream` is a `SimulationRNG` `"family"` stream opened once by
    `advance_time` and reused across every family tick in one call (§8),
    same convention as `diplomacy_stream`/`intrigue_stream`."""
    session = tx.session
    marriage = session.get(MarriageRow, marriage_id)
    if marriage is None or marriage.status != "married":
        return [], False

    spouse_a_state = session.get(CharacterStateRow, marriage.spouse_a_id)
    spouse_b_state = session.get(CharacterStateRow, marriage.spouse_b_id)
    if (
        spouse_a_state is None
        or not spouse_a_state.alive
        or spouse_b_state is None
        or not spouse_b_state.alive
    ):
        return [], False

    if not resolve_conception(random_roll=stream.uniform(0.0, 1.0)):
        return [], True

    spouse_a = session.get(CharacterRow, marriage.spouse_a_id)
    spouse_b = session.get(CharacterRow, marriage.spouse_b_id)
    if spouse_a.sex == spouse_b.sex:
        # this pairing can't produce a biological heir the way this
        # module models conception — the marriage's political effects
        # still stand, just no heir from it
        return [], True

    if spouse_a.sex == "male":
        father_id, mother_id = marriage.spouse_a_id, marriage.spouse_b_id
    else:
        father_id, mother_id = marriage.spouse_b_id, marriage.spouse_a_id

    sex = resolve_child_sex(random_roll=stream.uniform(0.0, 1.0))
    child = conceive_child(
        tx,
        father_id=father_id,
        mother_id=mother_id,
        location_id=spouse_a_state.location_id,
        sex=sex,
        occurred_on=occurred_on,
        given_name_roll=stream.uniform(0.0, 1.0),
    )
    birth_event = Event(
        id=f"evt_{uuid.uuid4().hex}",
        type="child_born",
        occurred_on=occurred_on,
        actor_ids=(father_id, mother_id, child.id),
        location_id=spouse_a_state.location_id,
        payload={
            "marriage_id": marriage_id,
            "character_id": child.id,
            "name": child.name,
            "sex": sex,
        },
    )
    return [birth_event], True
