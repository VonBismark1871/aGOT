"""Claims and beliefs (docs/architecture.md §14-§16, Implementation
Spec 011).

`get_claim*` read world truth; `get_belief`/`record_belief` read/write
one character's opinion. **World truth is never returned to a query tool
directly** — CLAUDE.md rule 8 and §39: there is no `query_world_truth`
reachable by the game-master agent. `mcp.queries` calls `get_belief` (or
gets `None`, meaning "no information"), never `get_claim`.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from westeros_sim.persistence.models.knowledge import BeliefRow, ClaimRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction


def get_claim(session: Session, claim_id: str) -> ClaimRow | None:
    return session.get(ClaimRow, claim_id)


def get_claim_by_subject_predicate(
    session: Session, subject_id: str, predicate: str
) -> ClaimRow | None:
    stmt = select(ClaimRow).where(
        ClaimRow.subject_id == subject_id, ClaimRow.predicate == predicate
    )
    return session.execute(stmt).scalars().first()


def get_belief(session: Session, character_id: str, claim_id: str) -> BeliefRow | None:
    return session.get(BeliefRow, (character_id, claim_id))


def record_belief(
    tx: SqlAlchemyWorldTransaction,
    *,
    character_id: str,
    claim_id: str,
    believed_value: bool,
    confidence: float,
    source: str,
) -> BeliefRow:
    """Create or overwrite `character_id`'s belief about `claim_id`."""
    session = tx.session
    row = session.get(BeliefRow, (character_id, claim_id))
    if row is None:
        row = BeliefRow(character_id=character_id, claim_id=claim_id)
        session.add(row)
    row.believed_value = believed_value
    row.confidence = confidence
    row.source = source
    return row
