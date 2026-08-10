"""Marriage and betrothal (docs/architecture.md §31, Implementation Spec
017). `create_marriage`/`create_betrothal` are the only way `marriages`
rows are written — reached only from `make_diplomatic_offer` accepting a
`marriage_offered`/`betrothal_offered` term, tied to the `Event` that
justifies it, same pattern as `application.services.relationships`.

Only an active `"married"` union blocks a new one — a character can
still be offered a second, conflicting betrothal (broken engagements are
real; nothing here resolves the conflict, it just doesn't forbid it).
"""

from __future__ import annotations

import uuid

from sqlalchemy import select

from westeros_sim.domain.errors import PreconditionError
from westeros_sim.domain.events import Event
from westeros_sim.persistence.models.marriages import MarriageRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction


def get_active_marriage(tx: SqlAlchemyWorldTransaction, character_id: str) -> MarriageRow | None:
    """The character's current `"married"` union, if any — a betrothal
    doesn't count as active for the "already married" precondition."""
    stmt = select(MarriageRow).where(
        MarriageRow.status == "married",
        (MarriageRow.spouse_a_id == character_id) | (MarriageRow.spouse_b_id == character_id),
    )
    return tx.session.execute(stmt).scalars().first()


def _create(
    tx: SqlAlchemyWorldTransaction,
    *,
    spouse_a_id: str,
    spouse_b_id: str,
    status: str,
    source_event: Event,
) -> MarriageRow:
    if spouse_a_id == spouse_b_id:
        raise PreconditionError("a character cannot marry themselves")
    for character_id in (spouse_a_id, spouse_b_id):
        if get_active_marriage(tx, character_id) is not None:
            raise PreconditionError(f"{character_id!r} is already married")

    row = MarriageRow(
        id=f"marriage_{uuid.uuid4().hex}",
        spouse_a_id=spouse_a_id,
        spouse_b_id=spouse_b_id,
        status=status,
        recorded_year=source_event.occurred_on.year,
        recorded_moon=source_event.occurred_on.moon,
        recorded_day=source_event.occurred_on.day,
    )
    tx.session.add(row)
    return row


def create_marriage(
    tx: SqlAlchemyWorldTransaction, *, spouse_a_id: str, spouse_b_id: str, source_event: Event
) -> MarriageRow:
    return _create(
        tx, spouse_a_id=spouse_a_id, spouse_b_id=spouse_b_id, status="married",
        source_event=source_event,
    )


def create_betrothal(
    tx: SqlAlchemyWorldTransaction, *, spouse_a_id: str, spouse_b_id: str, source_event: Event
) -> MarriageRow:
    return _create(
        tx, spouse_a_id=spouse_a_id, spouse_b_id=spouse_b_id, status="betrothed",
        source_event=source_event,
    )
