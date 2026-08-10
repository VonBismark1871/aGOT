from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from westeros_sim.persistence.models.events import EventRow


def list_events(session: Session, *, actor_id: str | None = None) -> list[EventRow]:
    """Every event, optionally filtered to those an actor participated in.

    This reads the full ledger — it is *not* knowledge-filtered. Player-
    and NPC-facing queries must go through the knowledge system
    (Implementation Spec 011) instead of calling this directly.
    """
    stmt = select(EventRow).order_by(EventRow.world_revision)
    rows = session.execute(stmt).scalars().all()
    if actor_id is None:
        return list(rows)
    return [row for row in rows if actor_id in row.actor_ids]
