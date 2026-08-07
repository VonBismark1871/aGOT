"""Relationship mutation and history (docs/architecture.md §11,
Implementation Spec 009).

`apply_relationship_change` is the *only* way `relationships` /
`relationship_changes` rows are ever written. It is not an MCP tool and
never will be (CLAUDE.md rule 3) — only a `CommandHandler` calls it, and
only alongside the `Event` that justifies the change, which is what "changes
only through domain events" (§11) means in practice: no change without a
concrete, already-recorded reason.
"""

from __future__ import annotations

import datetime as dt
import uuid

from sqlalchemy import select

from westeros_sim.domain.events import Event
from westeros_sim.domain.relationships import RELATIONSHIP_DIMENSIONS, clamp
from westeros_sim.persistence.models.relationships import RelationshipChangeRow, RelationshipRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction


def get_relationship(
    tx: SqlAlchemyWorldTransaction, subject_id: str, object_id: str
) -> RelationshipRow | None:
    return tx.session.get(RelationshipRow, (subject_id, object_id))


def get_relationship_history(
    tx: SqlAlchemyWorldTransaction, subject_id: str, object_id: str
) -> list[RelationshipChangeRow]:
    stmt = (
        select(RelationshipChangeRow)
        .where(
            RelationshipChangeRow.subject_id == subject_id,
            RelationshipChangeRow.object_id == object_id,
        )
        .order_by(RelationshipChangeRow.world_revision)
    )
    return list(tx.session.execute(stmt).scalars().all())


def apply_relationship_change(
    tx: SqlAlchemyWorldTransaction,
    *,
    source_event: Event,
    subject_id: str,
    object_id: str,
    dimension: str,
    delta: float,
    reason: str,
) -> RelationshipRow:
    if dimension not in RELATIONSHIP_DIMENSIONS:
        raise ValueError(f"unknown relationship dimension {dimension!r}")
    if subject_id == object_id:
        raise ValueError("a character cannot have a relationship with themselves")

    session = tx.session
    row = session.get(RelationshipRow, (subject_id, object_id))
    if row is None:
        row = RelationshipRow(
            subject_id=subject_id,
            object_id=object_id,
            **dict.fromkeys(RELATIONSHIP_DIMENSIONS, 0.0),
        )
        session.add(row)

    new_value = clamp(getattr(row, dimension) + delta)
    setattr(row, dimension, new_value)

    session.add(
        RelationshipChangeRow(
            id=f"relchg_{uuid.uuid4().hex}",
            subject_id=subject_id,
            object_id=object_id,
            dimension=dimension,
            delta=delta,
            new_value=new_value,
            reason=reason,
            event_id=source_event.id,
            world_revision=tx.world_revision + 1,
            recorded_at=dt.datetime.now(dt.UTC),
        )
    )
    return row
