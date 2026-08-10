"""The `plots` / `plot_participants` tables (docs/architecture.md §37,
Implementation Spec 018).

`sponsor_id`/`target_id` are foreign keys; participants are a separate
table since a plot can have any number of conspirators beyond the
sponsor (§37's `participants`). `status` starts `"active"` and ends in
exactly one of `"exposed"`, `"succeeded"`, or `"failed"` — never
deleted, so a resolved plot stays in the historical record.
"""

from __future__ import annotations

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from westeros_sim.persistence.models.base import Base


class PlotRow(Base):
    __tablename__ = "plots"

    id: Mapped[str] = mapped_column(primary_key=True)
    type: Mapped[str] = mapped_column(default="assassination")
    sponsor_id: Mapped[str] = mapped_column(ForeignKey("characters.id"))
    target_id: Mapped[str] = mapped_column(ForeignKey("characters.id"))
    secrecy: Mapped[float]
    progress: Mapped[float] = mapped_column(default=0.0)
    resources: Mapped[float] = mapped_column(default=0.0)
    status: Mapped[str] = mapped_column(default="active")


class PlotParticipantRow(Base):
    __tablename__ = "plot_participants"

    plot_id: Mapped[str] = mapped_column(ForeignKey("plots.id"), primary_key=True)
    character_id: Mapped[str] = mapped_column(ForeignKey("characters.id"), primary_key=True)
