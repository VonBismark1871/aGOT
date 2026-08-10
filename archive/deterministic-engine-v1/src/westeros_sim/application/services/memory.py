"""Memory formation and retrieval (docs/architecture.md §17-§18,
Implementation Spec 012).

`form_memory` is the only way a `MemoryRow` is created, and — matching
the pattern `relationships` established — always alongside the `Event`
it's about; "memories are created from perceived events" isn't optional
framing, it's the whole point of `event_id` never being null.

`retrieve_relevant_memories` is the real, working half of §18: it loads a
character's memories, joins each to the event it's about (for relevance
and recency), optionally weighs in the rememberer's relationship toward
whoever the query concerns, and hands the scoring to
`domain.memory.score_memory`/`rank_memories`. This is the mechanism §92's
"why doesn't Corlys trust me" test depends on existing — turning that into
an actual natural-language answer is narration, still the game master's
job, not this function's.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from westeros_sim.domain.events import Event
from westeros_sim.domain.memory import ScoredMemory, rank_memories, score_memory
from westeros_sim.domain.memory.model import Memory
from westeros_sim.persistence.models.events import EventRow
from westeros_sim.persistence.models.memory import MemoryRow
from westeros_sim.persistence.models.relationships import RelationshipRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction


def form_memory(
    tx: SqlAlchemyWorldTransaction,
    *,
    source_event: Event,
    character_id: str,
    interpretation: str,
    salience: float,
    valence: float,
    confidence: float,
) -> MemoryRow:
    row = MemoryRow(
        id=f"mem_{uuid.uuid4().hex}",
        character_id=character_id,
        event_id=source_event.id,
        interpretation=interpretation,
        salience=salience,
        valence=valence,
        confidence=confidence,
        world_revision=tx.world_revision + 1,
    )
    tx.session.add(row)
    return row


def list_memories(session: Session, character_id: str) -> list[MemoryRow]:
    stmt = select(MemoryRow).where(MemoryRow.character_id == character_id)
    return list(session.execute(stmt).scalars().all())


def retrieve_relevant_memories(
    session: Session,
    character_id: str,
    *,
    current_world_revision: int,
    about_character_id: str | None = None,
    recency_half_life: float = 100.0,
    limit: int | None = None,
) -> list[ScoredMemory]:
    """`character_id`'s memories, ranked by §18's score. If
    `about_character_id` is given, only memories of events that character
    participated in count as "relevant", and `character_id`'s relationship
    toward them contributes a `relationship` term — the more emotionally
    charged that relationship (in either direction), the more retrievable
    memories concerning them are."""
    relationship_weight = 0.0
    if about_character_id is not None:
        relationship = session.get(RelationshipRow, (character_id, about_character_id))
        if relationship is not None:
            relationship_weight = (
                abs(relationship.affection) + abs(relationship.resentment)
            ) / 200.0

    scored: list[ScoredMemory] = []
    for row in list_memories(session, character_id):
        event = session.get(EventRow, row.event_id)
        participants = set(event.actor_ids) if event is not None else set()
        is_relevant = about_character_id is None or about_character_id in participants

        memory = Memory(
            id=row.id,
            character_id=row.character_id,
            event_id=row.event_id,
            interpretation=row.interpretation,
            salience=row.salience,
            valence=row.valence,
            confidence=row.confidence,
        )
        scored.append(
            score_memory(
                memory,
                is_relevant=is_relevant,
                world_revision=row.world_revision,
                current_world_revision=current_world_revision,
                relationship_weight=relationship_weight,
                recency_half_life=recency_half_life,
            )
        )

    return rank_memories(scored, limit=limit)
