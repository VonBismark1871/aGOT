"""The `goals` table (docs/architecture.md §12).

Mirrors `domain.goals.Goal` field-for-field. Nothing writes to this table
yet — Implementation Spec 014's strategic tick is what creates, updates,
and completes goals as part of autonomous NPC simulation; this is the
storage it will use.
"""

from __future__ import annotations

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from westeros_sim.persistence.models.base import Base


class GoalRow(Base):
    __tablename__ = "goals"

    id: Mapped[str] = mapped_column(primary_key=True)
    character_id: Mapped[str] = mapped_column(ForeignKey("characters.id"))
    type: Mapped[str]
    target_id: Mapped[str | None] = mapped_column(default=None)

    priority: Mapped[float]
    utility: Mapped[float]
    progress: Mapped[float] = mapped_column(default=0.0)

    deadline_year: Mapped[int | None] = mapped_column(default=None)
    deadline_moon: Mapped[int | None] = mapped_column(default=None)
    deadline_day: Mapped[int | None] = mapped_column(default=None)

    visibility: Mapped[str] = mapped_column(default="public")
    status: Mapped[str] = mapped_column(default="active")
