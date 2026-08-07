"""The `title_holders` table: who currently holds each title
(docs/architecture.md §28-§29).

The title *catalog* (name, succession law, territory, de jure liege
title) is immutable lore, already compiled into `lore.sqlite`
(`lore.models.LoreTitleRow`). This table only tracks the one thing that
changes during a campaign: who holds it right now — starting with
whatever `scenarios.loader` seeds it to (Implementation Spec 005).
Contested claims, regencies, and succession resolution are the fuller
Titles system (§28) and land with the specs that need them.
"""

from __future__ import annotations

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from westeros_sim.persistence.models.base import Base


class TitleHolderRow(Base):
    __tablename__ = "title_holders"

    title_id: Mapped[str] = mapped_column(primary_key=True)
    """References a `LoreTitleRow.id` in `lore.sqlite` — not a foreign key
    here, since `lore.sqlite` is a different database file."""
    holder_character_id: Mapped[str | None] = mapped_column(
        ForeignKey("characters.id"), default=None
    )
    """`None` means the title is vacant (docs/architecture.md §28, §74)."""
    succession_law: Mapped[str | None] = mapped_column(default=None)
    """Copied from `LoreTitleRow.succession_law` at bootstrap (Implementation
    Spec 024) — campaign-local because it's read at runtime by `application.
    services.succession.resolve_succession_on_death`, which has no access
    to lore.sqlite once play has started (the same reason `locations.
    controlling_house_id` exists, Spec 022). Only `"male-preference_
    cognatic_primogeniture"` has a computable automatic heir; `"conquest"`
    and `"designated_heir"` leave the title vacant on death, same as
    `prince_of_dragonstone`'s own deliberately-vacant seed (§74) — neither
    can algorithmically invent a conqueror or a named successor."""
