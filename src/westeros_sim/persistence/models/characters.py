"""The `characters` / `character_state` tables: the identity/mutable-state
split from docs/architecture.md §9.

`CharacterRow` carries what doesn't change once a character exists;
`CharacterStateRow` carries what a command can change. Fields belonging to
later systems (titles, wealth, allegiance, injuries — §9) are added by the
specs that own those systems (013 diplomacy, 015 economy, 016 military)
rather than guessed at here.
"""

from __future__ import annotations

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from westeros_sim.persistence.models.base import Base


class CharacterRow(Base):
    __tablename__ = "characters"

    id: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]
    sex: Mapped[str]
    birth_year: Mapped[int | None] = mapped_column(default=None)
    birth_moon: Mapped[int | None] = mapped_column(default=None)
    birth_day: Mapped[int | None] = mapped_column(default=None)
    house_id: Mapped[str | None] = mapped_column(default=None)
    """References a house's identity — the house *catalog* stays in
    lore.sqlite (§54); this is only which one a character draws a
    treasury from (§29, §33, Spec 015). `None` for characters with no
    house tie (dragonseeds, sellswords, maesters, ...)."""
    father_id: Mapped[str | None] = mapped_column(ForeignKey("characters.id"), default=None)
    mother_id: Mapped[str | None] = mapped_column(ForeignKey("characters.id"), default=None)
    """Parentage (Implementation Spec 024) — seeded at bootstrap from
    `LoreCharacterRow.father_id`/`mother_id` when the parent is also part
    of the campaign, and set directly for a child born mid-campaign
    (`application.services.family.conceive_child`). This is what makes
    automatic succession (`domain.family.succession.resolve_heir`)
    possible at all: a title's heir is found by walking this field, not
    invented at the moment someone dies."""


class CharacterStateRow(Base):
    __tablename__ = "character_state"

    character_id: Mapped[str] = mapped_column(
        ForeignKey("characters.id"), primary_key=True
    )
    alive: Mapped[bool] = mapped_column(default=True)
    location_id: Mapped[str | None] = mapped_column(
        ForeignKey("locations.id"), default=None
    )
    health: Mapped[float] = mapped_column(default=1.0)
    """0.0 (dead/incapacitated) to 1.0 (unhurt). Wounds/diseases as their
    own tracked entities are a later system."""
    current_activity: Mapped[str | None] = mapped_column(default=None)
    """Free-text placeholder until `Activity` (§24) lands in Spec 006."""
    held_by_house_id: Mapped[str | None] = mapped_column(default=None)
    """Not a foreign key — houses live in lore.sqlite, same relationship
    `characters.house_id` already has. Set when this character is sent to
    live at another house's court as a diplomatic hostage (§31's
    "hostage", Implementation Spec 017) — a voluntary guarantee, not a
    captured prisoner (§31's separate, still-unmodeled "prisoner_exchange"
    would need battles to produce actual captures first)."""
