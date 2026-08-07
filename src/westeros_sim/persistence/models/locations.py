"""The `locations` table: nodes of the travel graph
(docs/architecture.md §25-§26).

Routes, terrain, and pathfinding costs are Implementation Spec 006
concerns; this table only carries what a location *is*.
"""

from __future__ import annotations

from sqlalchemy.orm import Mapped, mapped_column

from westeros_sim.persistence.models.base import Base


class LocationRow(Base):
    __tablename__ = "locations"

    id: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]
    type: Mapped[str]
    """e.g. "castle", "town", "ruin" — free-form until Spec 004 fixes a
    lore schema for it."""
    region: Mapped[str | None] = mapped_column(default=None)
    pos_x: Mapped[float | None] = mapped_column(default=None)
    pos_y: Mapped[float | None] = mapped_column(default=None)
