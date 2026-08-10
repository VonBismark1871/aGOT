"""SQLAlchemy models for compiled `lore.sqlite` (docs/architecture.md §57).

Deliberately a *separate* `DeclarativeBase` from
`persistence.models.Base`: `lore.sqlite` is a different file with a
different lifecycle — compiled from YAML, read-only afterwards, and never
touched by a `WorldTransaction`. `scenarios.loader` (Spec 005) reads from
it to seed a new `campaign.sqlite`; nothing else does.
"""

from __future__ import annotations

from sqlalchemy import JSON
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class LoreBase(DeclarativeBase):
    """Declarative base for `lore.sqlite` only."""


class LoreCharacterRow(LoreBase):
    __tablename__ = "characters"

    id: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]
    sex: Mapped[str]
    house_id: Mapped[str | None] = mapped_column(default=None)
    birth_year: Mapped[int | None] = mapped_column(default=None)
    birth_moon: Mapped[int | None] = mapped_column(default=None)
    birth_day: Mapped[int | None] = mapped_column(default=None)
    father_id: Mapped[str | None] = mapped_column(default=None)
    mother_id: Mapped[str | None] = mapped_column(default=None)
    parentage_status: Mapped[str | None] = mapped_column(default=None)
    parentage_disputed_candidates: Mapped[list[str]] = mapped_column(JSON, default=list)
    traits: Mapped[dict[str, float]] = mapped_column(JSON, default=dict)
    tags: Mapped[list[str]] = mapped_column(JSON, default=list)
    source_refs: Mapped[list[str]] = mapped_column(JSON, default=list)


class LoreHouseRow(LoreBase):
    __tablename__ = "houses"

    id: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]
    seat_location_id: Mapped[str | None] = mapped_column(default=None)
    liege_house_id: Mapped[str | None] = mapped_column(default=None)
    region: Mapped[str | None] = mapped_column(default=None)
    tags: Mapped[list[str]] = mapped_column(JSON, default=list)
    source_refs: Mapped[list[str]] = mapped_column(JSON, default=list)


class LoreLocationRow(LoreBase):
    __tablename__ = "locations"

    id: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]
    type: Mapped[str]
    region: Mapped[str | None] = mapped_column(default=None)
    pos_x: Mapped[float | None] = mapped_column(default=None)
    pos_y: Mapped[float | None] = mapped_column(default=None)
    source_refs: Mapped[list[str]] = mapped_column(JSON, default=list)


class LoreDragonRow(LoreBase):
    __tablename__ = "dragons"

    id: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]
    rider_character_id: Mapped[str | None] = mapped_column(default=None)
    hatch_year: Mapped[int | None] = mapped_column(default=None)
    tags: Mapped[list[str]] = mapped_column(JSON, default=list)
    source_refs: Mapped[list[str]] = mapped_column(JSON, default=list)


class LoreTitleRow(LoreBase):
    __tablename__ = "titles"

    id: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]
    de_jure_liege_title_id: Mapped[str | None] = mapped_column(default=None)
    territory_location_id: Mapped[str | None] = mapped_column(default=None)
    initial_holder_character_id: Mapped[str | None] = mapped_column(default=None)
    succession_law: Mapped[str | None] = mapped_column(default=None)
    source_refs: Mapped[list[str]] = mapped_column(JSON, default=list)


class LoreRouteRow(LoreBase):
    __tablename__ = "routes"

    id: Mapped[str] = mapped_column(primary_key=True)
    from_location_id: Mapped[str]
    to_location_id: Mapped[str]
    modes: Mapped[list[str]] = mapped_column(JSON, default=list)
    distance: Mapped[float | None] = mapped_column(default=None)
    travel_days: Mapped[dict[str, float]] = mapped_column(JSON, default=dict)
    source_refs: Mapped[list[str]] = mapped_column(JSON, default=list)
