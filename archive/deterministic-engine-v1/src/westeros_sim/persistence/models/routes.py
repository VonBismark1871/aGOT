"""The `routes` table: campaign's copy of the travel graph
(docs/architecture.md §25-§26).

Copied verbatim from `lore.sqlite` at scenario bootstrap (Spec 005),
same as characters and locations — so that command handlers only ever
read `campaign.sqlite` at runtime and never open `lore.sqlite` directly.
"""

from __future__ import annotations

from sqlalchemy import JSON, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from westeros_sim.persistence.models.base import Base


class RouteRow(Base):
    __tablename__ = "routes"

    id: Mapped[str] = mapped_column(primary_key=True)
    from_location_id: Mapped[str] = mapped_column(ForeignKey("locations.id"))
    to_location_id: Mapped[str] = mapped_column(ForeignKey("locations.id"))
    modes: Mapped[list[str]] = mapped_column(JSON, default=list)
    distance: Mapped[float | None] = mapped_column(default=None)
    travel_days: Mapped[dict[str, float]] = mapped_column(JSON, default=dict)
