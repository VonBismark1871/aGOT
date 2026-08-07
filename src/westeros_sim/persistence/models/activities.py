"""The `activities` table: long-running actions (docs/architecture.md §24).

Spec 006 only produces `"travel"` activities; the shape is generic enough
for whatever future long-running actions (sieges, voyages, spy missions)
need the same start/expected-end/status lifecycle.
"""

from __future__ import annotations

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from westeros_sim.persistence.models.base import Base


class ActivityRow(Base):
    __tablename__ = "activities"

    id: Mapped[str] = mapped_column(primary_key=True)
    type: Mapped[str]
    actor_id: Mapped[str] = mapped_column(ForeignKey("characters.id"))

    origin_location_id: Mapped[str | None] = mapped_column(
        ForeignKey("locations.id"), default=None
    )
    destination_location_id: Mapped[str | None] = mapped_column(
        ForeignKey("locations.id"), default=None
    )
    mode: Mapped[str | None] = mapped_column(default=None)

    start_year: Mapped[int]
    start_moon: Mapped[int]
    start_day: Mapped[int]
    expected_end_year: Mapped[int]
    expected_end_moon: Mapped[int]
    expected_end_day: Mapped[int]

    status: Mapped[str] = mapped_column(default="active")
    """One of "active", "completed", "interrupted"."""
