"""The `marriages` table (docs/architecture.md §31, Implementation Spec
017).

One row per union between two characters, `status` distinguishing a
`"betrothed"` (future) commitment from an actual `"married"` one — §31
lists `marriage` and `betrothal` as separate offer terms with different
weight (a betrothal is a promise, not yet the thing itself). Nothing yet
advances a betrothal into a marriage on its own; that's a natural
follow-up once there's a reason for one to happen (a scheduled wedding
date, a broken-engagement event, ...).
"""

from __future__ import annotations

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from westeros_sim.persistence.models.base import Base


class MarriageRow(Base):
    __tablename__ = "marriages"

    id: Mapped[str] = mapped_column(primary_key=True)
    spouse_a_id: Mapped[str] = mapped_column(ForeignKey("characters.id"))
    spouse_b_id: Mapped[str] = mapped_column(ForeignKey("characters.id"))
    status: Mapped[str] = mapped_column(default="married")
    """`"married"` or `"betrothed"`."""
    recorded_year: Mapped[int]
    recorded_moon: Mapped[int]
    recorded_day: Mapped[int]
