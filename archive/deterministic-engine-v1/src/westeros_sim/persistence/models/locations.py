"""The `locations` table: nodes of the travel graph
(docs/architecture.md §25-§26).

Routes, terrain, and pathfinding costs are Implementation Spec 006
concerns; this table only carries what a location *is*. `controlling_
house_id` (Implementation Spec 022) is the one piece of *campaign* state
here — deliberately not lore (§54): which house militarily holds a
location can change (a siege capturing it), unlike a `LoreLocationRow`'s
name/type/position, which never does. It starts out seeded from each
house's `seat_location_id` at bootstrap and is otherwise only ever
written by `application.services.siege`. This is intentionally decoupled
from the Titles system (`title_holders`) — capturing a castle changes who
militarily controls it, not who legally holds its title; a title only
moves through `application.services.titles.transfer_title`, same as
before.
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
    controlling_house_id: Mapped[str | None] = mapped_column(default=None)
