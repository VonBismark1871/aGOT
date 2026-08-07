"""The `relationships` / `relationship_changes` tables
(docs/architecture.md §11, Implementation Spec 009).

`RelationshipRow` is the current directed state — `subject`'s feelings
toward `object`, not a mutual value. `RelationshipChangeRow` is the
explained history (§11's own framing: never just `opinion = +73`) —
every row here corresponds to exactly one call to
`application.services.relationships.apply_relationship_change`, which is
in turn only ever called by a command handler alongside the `Event` that
caused it.
"""

from __future__ import annotations

import datetime as dt

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from westeros_sim.persistence.models.base import Base


class RelationshipRow(Base):
    __tablename__ = "relationships"

    subject_id: Mapped[str] = mapped_column(ForeignKey("characters.id"), primary_key=True)
    object_id: Mapped[str] = mapped_column(ForeignKey("characters.id"), primary_key=True)

    affection: Mapped[float] = mapped_column(default=0.0)
    trust: Mapped[float] = mapped_column(default=0.0)
    respect: Mapped[float] = mapped_column(default=0.0)
    fear: Mapped[float] = mapped_column(default=0.0)
    obligation: Mapped[float] = mapped_column(default=0.0)
    resentment: Mapped[float] = mapped_column(default=0.0)


class RelationshipChangeRow(Base):
    __tablename__ = "relationship_changes"

    id: Mapped[str] = mapped_column(primary_key=True)
    subject_id: Mapped[str] = mapped_column(ForeignKey("characters.id"))
    object_id: Mapped[str] = mapped_column(ForeignKey("characters.id"))
    dimension: Mapped[str]
    delta: Mapped[float]
    new_value: Mapped[float]
    reason: Mapped[str]
    """Human-readable explanation — this *is* the "why" the blueprint asks
    for (§11), not just a number."""
    event_id: Mapped[str] = mapped_column(ForeignKey("events.id"))
    """The Event that caused this change. Never null — a relationship
    change with no causing event is exactly what §11's "only through
    domain events" forbids."""
    world_revision: Mapped[int]
    recorded_at: Mapped[dt.datetime]
    """Real-world (not in-game) timestamp, for debugging only."""
