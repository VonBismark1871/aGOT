"""The `sieges` table (docs/architecture.md §34-§36, Implementation Spec
022).

`army_id` is the besieging army; there's no separate defender row — a
siege targets a *location*, not another army (an enemy army physically
present is `engage_battle`'s job, not this one). `status` starts
`"active"` and ends in exactly one of `"succeeded"` (the location's
`controlling_house_id` transfers), `"broken"` (the besieger's morale
collapsed or its army was wiped out), or `"lifted"` (the besieger marched
away of their own accord) — never deleted, same historical-record
convention `plots`/`spy_missions` follow.
"""

from __future__ import annotations

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from westeros_sim.persistence.models.base import Base


class SiegeRow(Base):
    __tablename__ = "sieges"

    id: Mapped[str] = mapped_column(primary_key=True)
    army_id: Mapped[str] = mapped_column(ForeignKey("armies.id"))
    location_id: Mapped[str] = mapped_column(ForeignKey("locations.id"))
    besieger_house_id: Mapped[str]
    progress: Mapped[float] = mapped_column(default=0.0)
    status: Mapped[str] = mapped_column(default="active")
