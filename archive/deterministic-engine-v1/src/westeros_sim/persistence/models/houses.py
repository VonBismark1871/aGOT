"""The `house_treasuries` table (docs/architecture.md §29, §33,
Implementation Spec 015).

A house's full identity (seat, liege, region) stays lore (§54); this is
only the mutable economic state Spec 015 asks for: `gold`,
`monthly_income`, `monthly_expenses`. `house_id` isn't a foreign key here
— houses live in `lore.sqlite`, a different database file, same
relationship `routes`/`title_holders` already have to their lore
counterparts.
"""

from __future__ import annotations

from sqlalchemy.orm import Mapped, mapped_column

from westeros_sim.persistence.models.base import Base


class HouseTreasuryRow(Base):
    __tablename__ = "house_treasuries"

    house_id: Mapped[str] = mapped_column(primary_key=True)
    gold: Mapped[float] = mapped_column(default=0.0)
    monthly_income: Mapped[float] = mapped_column(default=0.0)
    monthly_expenses: Mapped[float] = mapped_column(default=0.0)
