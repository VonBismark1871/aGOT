"""Progressing an active siege by one tick (docs/architecture.md §34-§36,
Implementation Spec 022) — the siege analogue of `simulation.intrigue`'s
plot tick, reused by `advance_time` the same way. Unlike a plot tick, a
siege tick draws no `SimulationRNG` roll (`domain.military.siege.advance_
siege` is deterministic); it still needs `advance_time` to reschedule it,
since only `"active"` sieges keep ticking.
"""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from westeros_sim.domain.events import Event
from westeros_sim.domain.military.model import TROOP_TYPES, ArmyComposition, effective_power
from westeros_sim.domain.military.siege import advance_siege, fortification_strength
from westeros_sim.domain.military.supply import consume_supplies, starvation_morale_penalty
from westeros_sim.domain.time import GameDate
from westeros_sim.persistence.models.locations import LocationRow
from westeros_sim.persistence.models.military import ArmyRow
from westeros_sim.persistence.models.siege import SiegeRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction
from westeros_sim.simulation.scheduler import schedule_event

SIEGE_TICK_INTERVAL_DAYS = 7
SIEGE_BREAK_MORALE_THRESHOLD = 0.2


def schedule_next_siege_tick(session: Session, *, after: GameDate, siege_id: str) -> None:
    schedule_event(
        session,
        id=f"siegetick_{uuid.uuid4().hex}",
        execute_at=after.add_days(SIEGE_TICK_INTERVAL_DAYS),
        type="siege_tick",
        payload={"siege_id": siege_id},
    )


def run_siege_tick(
    tx: SqlAlchemyWorldTransaction, siege_id: str, *, occurred_on: GameDate
) -> list[Event]:
    """Returns every event created. Caller is responsible for appending
    them and for calling `schedule_next_siege_tick` again if the siege's
    `status` is still `"active"` afterward."""
    session = tx.session
    siege = session.get(SiegeRow, siege_id)
    if siege is None or siege.status != "active":  # pragma: no cover - defensive
        return []

    army = session.get(ArmyRow, siege.army_id)
    if army is None:  # pragma: no cover - defensive, FK guarantees this
        return []

    penalty = starvation_morale_penalty(army.supplies, SIEGE_TICK_INTERVAL_DAYS)
    army.supplies = consume_supplies(army.supplies, SIEGE_TICK_INTERVAL_DAYS)
    army.morale = max(0.0, min(1.0, army.morale - penalty))

    composition = ArmyComposition(
        **{troop_type: getattr(army, troop_type) for troop_type in TROOP_TYPES}
    )
    if army.morale <= SIEGE_BREAK_MORALE_THRESHOLD or composition.total_manpower() <= 0:
        siege.status = "broken"
        return [
            Event(
                id=f"evt_{uuid.uuid4().hex}",
                type="siege_broken",
                occurred_on=occurred_on,
                location_id=siege.location_id,
                payload={"siege_id": siege_id, "army_id": siege.army_id},
            )
        ]

    location = session.get(LocationRow, siege.location_id)
    if location is None:  # pragma: no cover - defensive, FK guarantees this
        return []

    besieger_power = effective_power(
        composition,
        morale=army.morale,
        fatigue=army.fatigue,
        supplies=army.supplies,
        cohesion=army.cohesion,
    )
    result = advance_siege(
        progress=siege.progress,
        besieger_power=besieger_power,
        fortification=fortification_strength(location.type),
    )
    siege.progress = result.new_progress

    if not result.captured:
        return []

    siege.status = "succeeded"
    previous_controller = location.controlling_house_id
    location.controlling_house_id = siege.besieger_house_id
    return [
        Event(
            id=f"evt_{uuid.uuid4().hex}",
            type="settlement_captured",
            occurred_on=occurred_on,
            location_id=siege.location_id,
            payload={
                "siege_id": siege_id,
                "army_id": siege.army_id,
                "captured_by": siege.besieger_house_id,
                "previous_controller": previous_controller,
            },
        )
    ]
