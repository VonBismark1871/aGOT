"""The `memories` table (docs/architecture.md §17).

`world_revision` is when the memory was formed (i.e. when its underlying
event happened) — the recency signal `domain.memory.retrieval` needs.
"""

from __future__ import annotations

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from westeros_sim.persistence.models.base import Base


class MemoryRow(Base):
    __tablename__ = "memories"

    id: Mapped[str] = mapped_column(primary_key=True)
    character_id: Mapped[str] = mapped_column(ForeignKey("characters.id"))
    event_id: Mapped[str] = mapped_column(ForeignKey("events.id"))
    interpretation: Mapped[str]
    salience: Mapped[float]
    valence: Mapped[float]
    confidence: Mapped[float]
    world_revision: Mapped[int]
