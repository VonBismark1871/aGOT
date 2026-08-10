"""Rumors (docs/architecture.md §16, Implementation Spec 019; multi-hop
spread added Spec 024). `create_rumor` is the only way a `RumorRow` is
written — reached from a succeeded `spread_rumor` espionage mission (the
original, `spread_radius=0`) or from `simulation.rumors.run_rumor_spread_
tick` (a later hop, `origin_rumor_id` carried over from its parent). A
rumor is public at whatever location a `RumorRow` for it currently
exists at, the instant it exists — `list_rumors_at_location` is how
anyone standing there could learn of it, the same visibility reasoning
`armies_present` already uses.
"""

from __future__ import annotations

from sqlalchemy import select

from westeros_sim.persistence.models.rumors import RumorRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction


def create_rumor(
    tx: SqlAlchemyWorldTransaction,
    *,
    rumor_id: str,
    subject_id: str,
    predicate: str,
    value: bool,
    source: str,
    confidence: float,
    distortion: float,
    location_id: str,
    spread_radius: int = 0,
    origin_rumor_id: str | None = None,
) -> RumorRow:
    row = RumorRow(
        id=rumor_id,
        subject_id=subject_id,
        predicate=predicate,
        value=value,
        source=source,
        confidence=confidence,
        distortion=distortion,
        spread_radius=spread_radius,
        location_id=location_id,
        origin_rumor_id=origin_rumor_id if origin_rumor_id is not None else rumor_id,
    )
    tx.session.add(row)
    return row


def list_rumors_at_location(tx: SqlAlchemyWorldTransaction, location_id: str) -> list[RumorRow]:
    stmt = select(RumorRow).where(RumorRow.location_id == location_id)
    return list(tx.session.execute(stmt).scalars().all())


def has_rumor_reached(
    tx: SqlAlchemyWorldTransaction, *, origin_rumor_id: str, location_id: str
) -> bool:
    """Whether some row descended from `origin_rumor_id` (or the
    original itself) already circulates at `location_id` — how a spread
    tick avoids creating a duplicate copy of a rumor at a location it's
    already reached."""
    stmt = select(RumorRow.id).where(
        RumorRow.origin_rumor_id == origin_rumor_id, RumorRow.location_id == location_id
    )
    return tx.session.execute(stmt).first() is not None
