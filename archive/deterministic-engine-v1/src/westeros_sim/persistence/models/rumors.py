"""The `rumors` table (docs/architecture.md §16, Implementation Spec
019; multi-hop spread added Spec 024). `location_id` is where *this row*
is circulating — one `RumorRow` per location a rumor has reached, not
one row that "moves". `spread_radius` (0 for the row a `spread_rumor`
mission creates) counts hops from there; `origin_rumor_id` links every
row descended from the same original rumor (a fresh row's own `id` for
an original, its parent's `origin_rumor_id` for every hop after) — how
`application.services.rumors.has_rumor_reached` checks whether a lineage
has already reached a given location without re-spreading into it.
"""

from __future__ import annotations

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from westeros_sim.persistence.models.base import Base


class RumorRow(Base):
    __tablename__ = "rumors"

    id: Mapped[str] = mapped_column(primary_key=True)
    subject_id: Mapped[str] = mapped_column(ForeignKey("characters.id"))
    predicate: Mapped[str]
    value: Mapped[bool]
    source: Mapped[str]
    confidence: Mapped[float]
    distortion: Mapped[float]
    spread_radius: Mapped[int] = mapped_column(default=0)
    location_id: Mapped[str] = mapped_column(ForeignKey("locations.id"))
    origin_rumor_id: Mapped[str] = mapped_column(ForeignKey("rumors.id"))
