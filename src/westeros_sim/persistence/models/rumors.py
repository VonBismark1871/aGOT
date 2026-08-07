"""The `rumors` table (docs/architecture.md §16, Implementation Spec
019). `location_id` is where a rumor was last known to be circulating —
the location a `spread_rumor` espionage mission targeted, not
necessarily where the underlying claim's subject actually is.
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
