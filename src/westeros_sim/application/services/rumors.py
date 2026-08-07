"""Rumors (docs/architecture.md §16, Implementation Spec 019).
`create_rumor` is the only way a `RumorRow` is written — reached only
from a succeeded `spread_rumor` espionage mission. A rumor here is
public at its location the instant it exists (§16's full communication-
graph spreading is out of scope, see `domain.knowledge.rumors`) —
`list_rumors_at_location` is how anyone standing there could learn of
it, the same visibility reasoning `armies_present` already uses.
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
) -> RumorRow:
    row = RumorRow(
        id=rumor_id,
        subject_id=subject_id,
        predicate=predicate,
        value=value,
        source=source,
        confidence=confidence,
        distortion=distortion,
        spread_radius=0,
        location_id=location_id,
    )
    tx.session.add(row)
    return row


def list_rumors_at_location(tx: SqlAlchemyWorldTransaction, location_id: str) -> list[RumorRow]:
    stmt = select(RumorRow).where(RumorRow.location_id == location_id)
    return list(tx.session.execute(stmt).scalars().all())
