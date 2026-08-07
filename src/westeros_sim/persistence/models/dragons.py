"""The `dragons` / `dragon_state` tables: the identity/mutable-state
split from docs/architecture.md §9, applied to dragons per §36
(Implementation Spec 016) — the same pattern `characters`/
`character_state` uses. `DragonRow` is copied verbatim from
`lore.sqlite`'s own `dragons` table at scenario bootstrap (identity never
changes); `DragonStateRow` is what a scenario or a battle can change.

A dragon isn't `+500 army strength` (§36) — `domain.military.dragons.
combat_power_bonus` reads `health`/`bond`/`experience` off this state to
size its actual battle contribution, not a flat number.
"""

from __future__ import annotations

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from westeros_sim.persistence.models.base import Base


class DragonRow(Base):
    __tablename__ = "dragons"

    id: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]
    rider_character_id: Mapped[str | None] = mapped_column(
        ForeignKey("characters.id"), default=None
    )
    hatch_year: Mapped[int | None] = mapped_column(default=None)


class DragonStateRow(Base):
    __tablename__ = "dragon_state"

    dragon_id: Mapped[str] = mapped_column(ForeignKey("dragons.id"), primary_key=True)
    alive: Mapped[bool] = mapped_column(default=True)
    location_id: Mapped[str | None] = mapped_column(ForeignKey("locations.id"), default=None)
    combat_power: Mapped[float] = mapped_column(default=10.0)
    """Baseline power before the health/bond/experience multipliers
    (`domain.military.dragons.combat_power_bonus`) apply — lore doesn't
    rank dragons by size/age yet (§36), so every scenario starts every
    dragon at the same baseline unless it overrides one."""
    health: Mapped[float] = mapped_column(default=1.0)
    bond: Mapped[float] = mapped_column(default=1.0)
    experience: Mapped[float] = mapped_column(default=0.0)
