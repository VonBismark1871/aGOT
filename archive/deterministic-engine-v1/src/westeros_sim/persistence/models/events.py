"""The `events` table: the append-only ledger (docs/architecture.md §6, §20).

Rows are never updated or deleted after insert — only `EventRepository`
(read-only) and `SqlAlchemyWorldTransaction.append_event` (insert-only)
touch this table.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

from sqlalchemy import JSON, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from westeros_sim.persistence.models.base import Base


class EventRow(Base):
    __tablename__ = "events"

    id: Mapped[str] = mapped_column(primary_key=True)
    type: Mapped[str]

    occurred_year: Mapped[int]
    occurred_moon: Mapped[int]
    occurred_day: Mapped[int]

    actor_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    location_id: Mapped[str | None] = mapped_column(
        ForeignKey("locations.id"), default=None
    )
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)

    world_revision: Mapped[int]
    """The world_revision this event was committed at — i.e. the revision
    produced by the command that created it."""
    recorded_at: Mapped[dt.datetime]
    """Real-world (not in-game) timestamp, for debugging only."""
