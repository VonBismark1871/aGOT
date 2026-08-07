"""Memory retrieval scoring (docs/architecture.md §18):
`memory_score = relevance + salience + relationship_weight + recency_weight`.

No vector database (§18 is explicit about this) — retrieval is a plain
weighted sum over signals the caller computes from real data (whether an
event's participants match what's being asked about, the memory's own
`salience`, the rememberer's relationship with who the memory concerns,
and how long ago it happened). This module only does the deterministic
arithmetic and ranking; gathering those signals from `campaign.sqlite`
is `application.services.memory`'s job, which is what keeps this pure and
independently testable.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from westeros_sim.domain.memory.model import Memory


@dataclass(frozen=True)
class ScoredMemory:
    memory: Memory
    score: float
    breakdown: Mapping[str, float]
    """relevance / salience / relationship / recency — for the same
    explainability reason `domain.goals.ScoredAction` carries one (§92:
    the engine should be able to justify its own answers from real data)."""


def score_memory(
    memory: Memory,
    *,
    is_relevant: bool,
    world_revision: int,
    current_world_revision: int,
    relationship_weight: float = 0.0,
    recency_half_life: float = 100.0,
) -> ScoredMemory:
    """`world_revision` is when the underlying event happened;
    `current_world_revision` is "now". `recency_half_life` is how many
    revisions must pass for the recency term to halve — the default of
    100 means a memory from 100 world-revisions ago scores half what an
    equally salient, equally relevant fresh memory would."""
    relevance = 1.0 if is_relevant else 0.0
    age = max(0, current_world_revision - world_revision)
    recency = 0.5 ** (age / recency_half_life) if recency_half_life > 0 else float(age == 0)

    breakdown = {
        "relevance": relevance,
        "salience": memory.salience,
        "relationship": relationship_weight,
        "recency": recency,
    }
    return ScoredMemory(memory=memory, score=sum(breakdown.values()), breakdown=breakdown)


def rank_memories(
    scored: Iterable[ScoredMemory], *, limit: int | None = None
) -> list[ScoredMemory]:
    ranked = sorted(scored, key=lambda s: s.score, reverse=True)
    return ranked[:limit] if limit is not None else ranked
