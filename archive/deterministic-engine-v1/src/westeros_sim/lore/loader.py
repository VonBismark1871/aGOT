"""Read-only access to a compiled `lore.sqlite` (docs/architecture.md §57).

Used by `scenarios.loader` (Implementation Spec 005) to seed a new
`campaign.sqlite`. Nothing here ever writes — `lore.sqlite` is a build
artifact of `lore.compiler.compile_lore`, not something a running campaign
mutates.
"""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import Engine, create_engine, select
from sqlalchemy.orm import Session

from westeros_sim.lore.models import (
    LoreCharacterRow,
    LoreDragonRow,
    LoreHouseRow,
    LoreLocationRow,
    LoreRouteRow,
    LoreTitleRow,
)


def open_lore_engine(path: str | Path) -> Engine:
    return create_engine(f"sqlite:///{path}")


def list_characters(session: Session) -> list[LoreCharacterRow]:
    return list(session.execute(select(LoreCharacterRow)).scalars().all())


def list_houses(session: Session) -> list[LoreHouseRow]:
    return list(session.execute(select(LoreHouseRow)).scalars().all())


def list_locations(session: Session) -> list[LoreLocationRow]:
    return list(session.execute(select(LoreLocationRow)).scalars().all())


def list_dragons(session: Session) -> list[LoreDragonRow]:
    return list(session.execute(select(LoreDragonRow)).scalars().all())


def list_titles(session: Session) -> list[LoreTitleRow]:
    return list(session.execute(select(LoreTitleRow)).scalars().all())


def list_routes(session: Session) -> list[LoreRouteRow]:
    return list(session.execute(select(LoreRouteRow)).scalars().all())
