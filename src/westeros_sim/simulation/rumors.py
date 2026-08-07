"""Spreading a rumor one hop at a time (docs/architecture.md §16,
Implementation Spec 024) — the rumor analogue of `simulation.intrigue`'s
plot tick. Unlike a plot, a rumor's tick doesn't reschedule *itself*
(one `RumorRow` only ever fans out once) — instead, each new hop it
successfully spreads to schedules its own tick, so the whole lineage
keeps expanding outward until `MAX_RUMOR_HOPS` caps it, the same
self-terminating recursion `domain.knowledge.rumor_spread` is built
around.
"""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from westeros_sim.application.services.movement import load_route_graph
from westeros_sim.application.services.rumors import create_rumor, has_rumor_reached
from westeros_sim.domain.events import Event
from westeros_sim.domain.knowledge.rumor_spread import (
    can_spread_further,
    resolve_spread_to_neighbor,
    spread_confidence,
    spread_distortion,
)
from westeros_sim.domain.time import GameDate
from westeros_sim.persistence.models.rumors import RumorRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction
from westeros_sim.simulation.rng import RNGStream
from westeros_sim.simulation.scheduler import schedule_event

RUMOR_SPREAD_TICK_INTERVAL_DAYS = 10


def schedule_next_rumor_spread_tick(session: Session, *, after: GameDate, rumor_id: str) -> None:
    schedule_event(
        session,
        id=f"rumortick_{uuid.uuid4().hex}",
        execute_at=after.add_days(RUMOR_SPREAD_TICK_INTERVAL_DAYS),
        type="rumor_spread_tick",
        payload={"rumor_id": rumor_id},
    )


def run_rumor_spread_tick(
    tx: SqlAlchemyWorldTransaction,
    rumor_id: str,
    *,
    stream: RNGStream,
    occurred_on: GameDate,
) -> list[Event]:
    """Returns every event created. Caller is responsible for appending
    them and for `schedule_next_rumor_spread_tick`-ing each newly-created
    hop — this function already does that itself for hops it creates
    directly, since a hop's own tick is a brand-new scheduled event tied
    to *its* id, not a reschedule of this one (§8: `stream` is a
    `SimulationRNG` `"rumor"` stream opened once by `advance_time` and
    reused across every rumor tick in one call, same convention as
    `diplomacy_stream`/`intrigue_stream`)."""
    session = tx.session
    rumor = session.get(RumorRow, rumor_id)
    if rumor is None or not can_spread_further(rumor.spread_radius):
        return []

    graph = load_route_graph(session)
    events: list[Event] = []

    for neighbor_id in sorted(graph.neighbors_of(rumor.location_id)):
        if has_rumor_reached(tx, origin_rumor_id=rumor.origin_rumor_id, location_id=neighbor_id):
            continue
        if not resolve_spread_to_neighbor(random_roll=stream.uniform(0.0, 1.0)):
            continue

        child_id = f"rumor_{uuid.uuid4().hex}"
        create_rumor(
            tx,
            rumor_id=child_id,
            subject_id=rumor.subject_id,
            predicate=rumor.predicate,
            value=rumor.value,
            source=rumor.source,
            confidence=spread_confidence(rumor.confidence),
            distortion=spread_distortion(rumor.distortion),
            location_id=neighbor_id,
            spread_radius=rumor.spread_radius + 1,
            origin_rumor_id=rumor.origin_rumor_id,
        )
        events.append(
            Event(
                id=f"evt_{uuid.uuid4().hex}",
                type="rumor_spread",
                occurred_on=occurred_on,
                location_id=neighbor_id,
                payload={
                    "rumor_id": child_id,
                    "origin_rumor_id": rumor.origin_rumor_id,
                    "spread_radius": rumor.spread_radius + 1,
                },
            )
        )
        if can_spread_further(rumor.spread_radius + 1):
            schedule_next_rumor_spread_tick(session, after=occurred_on, rumor_id=child_id)

    return events
