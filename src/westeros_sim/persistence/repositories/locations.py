from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from westeros_sim.persistence.models.locations import LocationRow


def get_location(session: Session, location_id: str) -> LocationRow | None:
    return session.get(LocationRow, location_id)


def list_locations(session: Session) -> list[LocationRow]:
    return list(session.execute(select(LocationRow)).scalars().all())
