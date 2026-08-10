"""The `scheduled_events` table: the scheduler's queue
(docs/architecture.md §23).

`simulation.scheduler` reads and fires these; `AdvanceTime` (Spec 006)
is the only command that ever causes one to fire. Payload shape is
per-`type` — e.g. a `"travel_arrival"` event's payload carries the
`activity_id` it should complete.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import JSON
from sqlalchemy.orm import Mapped, mapped_column

from westeros_sim.persistence.models.base import Base


class ScheduledEventRow(Base):
    __tablename__ = "scheduled_events"

    id: Mapped[str] = mapped_column(primary_key=True)
    type: Mapped[str]
    execute_year: Mapped[int]
    execute_moon: Mapped[int]
    execute_day: Mapped[int]
    priority: Mapped[int] = mapped_column(default=0)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(default="pending")
    """One of "pending", "fired", "cancelled"."""
