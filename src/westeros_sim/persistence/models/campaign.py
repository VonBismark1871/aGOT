"""The `campaign` table: a single-row header for the save file
(docs/architecture.md §65).

Carries both the campaign metadata *and* the world clock (§22) and world
revision (§7) — there is exactly one campaign per `campaign.sqlite`, so
there is no benefit to splitting those into separate tables yet.
"""

from __future__ import annotations

import datetime as dt

from sqlalchemy.orm import Mapped, mapped_column

from westeros_sim.persistence.models.base import Base


class CampaignRow(Base):
    __tablename__ = "campaign"

    id: Mapped[str] = mapped_column(primary_key=True)
    scenario_id: Mapped[str]
    engine_version: Mapped[str]
    schema_version: Mapped[int]
    rng_seed: Mapped[int]
    created_at: Mapped[dt.datetime]

    world_revision: Mapped[int] = mapped_column(default=0)

    clock_year: Mapped[int]
    clock_moon: Mapped[int]
    clock_day: Mapped[int]
