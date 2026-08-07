"""The `spy_missions` table (docs/architecture.md §38, Implementation
Spec 019).
"""

from __future__ import annotations

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from westeros_sim.persistence.models.base import Base


class SpyMissionRow(Base):
    __tablename__ = "spy_missions"

    id: Mapped[str] = mapped_column(primary_key=True)
    sponsor_id: Mapped[str] = mapped_column(ForeignKey("characters.id"))
    agent_id: Mapped[str] = mapped_column(ForeignKey("characters.id"))
    target_id: Mapped[str]
    """A character_id, army_id, secret_id, or location_id depending on
    `objective` — not a foreign key, since which table it references
    varies."""
    objective: Mapped[str]
    progress: Mapped[float] = mapped_column(default=0.0)
    secrecy: Mapped[float]
    risk: Mapped[float] = mapped_column(default=0.0)
    status: Mapped[str] = mapped_column(default="active")

    rumor_subject_id: Mapped[str | None] = mapped_column(
        ForeignKey("characters.id"), default=None
    )
    rumor_predicate: Mapped[str | None] = mapped_column(default=None)
    rumor_value: Mapped[bool | None] = mapped_column(default=None)
    """Only set for `objective="spread_rumor"` — `target_id` is the
    location the rumor spreads at, so the rumor's own claim-shaped
    content (§16) needs these separate columns."""
