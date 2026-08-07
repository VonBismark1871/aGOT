"""Secret reads and `record_secret_knowledge` (docs/architecture.md §19,
Implementation Spec 019). `record_secret_knowledge` is the only way a
`SecretKnowledgeRow` is written — reached only from a succeeded
`discover_secret` espionage mission (`simulation.espionage.
run_mission_tick`), never a direct AI tool.
"""

from __future__ import annotations

from westeros_sim.persistence.models.secrets import SecretKnowledgeRow, SecretRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction


def get_secret(tx: SqlAlchemyWorldTransaction, secret_id: str) -> SecretRow | None:
    return tx.session.get(SecretRow, secret_id)


def get_secret_knowledge(
    tx: SqlAlchemyWorldTransaction, *, secret_id: str, character_id: str
) -> SecretKnowledgeRow | None:
    return tx.session.get(SecretKnowledgeRow, (secret_id, character_id))


def record_secret_knowledge(
    tx: SqlAlchemyWorldTransaction,
    *,
    secret_id: str,
    character_id: str,
    confidence: float,
    source: str,
) -> SecretKnowledgeRow:
    row = get_secret_knowledge(tx, secret_id=secret_id, character_id=character_id)
    if row is None:
        row = SecretKnowledgeRow(
            secret_id=secret_id, character_id=character_id, confidence=confidence, source=source
        )
        tx.session.add(row)
    else:
        row.confidence = confidence
        row.source = source
    return row
