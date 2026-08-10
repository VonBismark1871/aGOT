"""Starting a siege (docs/architecture.md §34-§36, Implementation Spec
022). `start_siege` is the only way a `SiegeRow` is created; advancing
one tick by tick — and applying `settlement_captured` when it succeeds —
is `simulation.siege`'s job, mirroring `application.services.intrigue`'s
split from `simulation.intrigue`.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select

from westeros_sim.domain.errors import PreconditionError
from westeros_sim.domain.events import Event
from westeros_sim.persistence.clock import SqlAlchemyWorldClock
from westeros_sim.persistence.models.locations import LocationRow
from westeros_sim.persistence.models.military import ArmyRow
from westeros_sim.persistence.models.siege import SiegeRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction


def get_siege(tx: SqlAlchemyWorldTransaction, siege_id: str) -> SiegeRow | None:
    return tx.session.get(SiegeRow, siege_id)


def get_active_siege_for_army(tx: SqlAlchemyWorldTransaction, army_id: str) -> SiegeRow | None:
    stmt = select(SiegeRow).where(SiegeRow.army_id == army_id, SiegeRow.status == "active")
    return tx.session.execute(stmt).scalars().first()


def start_siege(tx: SqlAlchemyWorldTransaction, *, siege_id: str, army_id: str) -> Event:
    session = tx.session
    if session.get(SiegeRow, siege_id) is not None:
        raise PreconditionError(f"siege {siege_id!r} already exists")

    army = session.get(ArmyRow, army_id)
    if army is None:
        raise PreconditionError(f"unknown army {army_id!r}")
    if army.destination_id is not None:
        raise PreconditionError(f"army {army_id!r} is marching and cannot lay siege")
    if get_active_siege_for_army(tx, army_id) is not None:
        raise PreconditionError(f"army {army_id!r} is already besieging somewhere")

    location = session.get(LocationRow, army.location_id)
    if location is None:  # pragma: no cover - defensive, FK guarantees this
        raise PreconditionError(f"unknown location {army.location_id!r}")
    if location.controlling_house_id is None:
        raise PreconditionError(f"{location.id!r} has no controlling house to besiege")
    if location.controlling_house_id == army.owner_house_id:
        raise PreconditionError(f"{army.owner_house_id!r} already controls {location.id!r}")

    existing_siege = session.execute(
        select(SiegeRow).where(
            SiegeRow.location_id == location.id, SiegeRow.status == "active"
        )
    ).scalars().first()
    if existing_siege is not None:
        raise PreconditionError(f"{location.id!r} is already under siege")

    for other_army in session.execute(
        select(ArmyRow).where(ArmyRow.location_id == location.id)
    ).scalars():
        if other_army.id != army_id and other_army.owner_house_id != army.owner_house_id:
            raise PreconditionError(
                f"an enemy army holds the field at {location.id!r} — engage_battle first"
            )

    session.add(
        SiegeRow(
            id=siege_id,
            army_id=army_id,
            location_id=location.id,
            besieger_house_id=army.owner_house_id,
            progress=0.0,
            status="active",
        )
    )

    clock = SqlAlchemyWorldClock(session)
    return Event(
        id=f"evt_{uuid.uuid4().hex}",
        type="siege_started",
        occurred_on=clock.current_date,
        actor_ids=(army.commander_character_id,) if army.commander_character_id else (),
        location_id=location.id,
        payload={
            "siege_id": siege_id,
            "army_id": army_id,
            "besieger_house_id": army.owner_house_id,
            "defender_house_id": location.controlling_house_id,
        },
    )
