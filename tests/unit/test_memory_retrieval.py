from westeros_sim.domain.memory import Memory, rank_memories, score_memory


def _memory(**overrides) -> Memory:
    payload = {
        "id": "mem_1",
        "character_id": "corlys_velaryon",
        "event_id": "evt_1",
        "interpretation": "He humiliated me publicly.",
        "salience": 0.91,
        "valence": -0.74,
        "confidence": 1.0,
    }
    payload.update(overrides)
    return Memory(**payload)


def test_score_sums_the_four_terms() -> None:
    memory = _memory(salience=0.5)
    scored = score_memory(
        memory,
        is_relevant=True,
        world_revision=100,
        current_world_revision=100,
        relationship_weight=0.3,
    )
    assert scored.breakdown == {
        "relevance": 1.0,
        "salience": 0.5,
        "relationship": 0.3,
        "recency": 1.0,  # age 0 -> full recency
    }
    assert scored.score == 1.0 + 0.5 + 0.3 + 1.0


def test_irrelevant_memory_loses_the_relevance_term() -> None:
    memory = _memory()
    scored = score_memory(
        memory, is_relevant=False, world_revision=100, current_world_revision=100
    )
    assert scored.breakdown["relevance"] == 0.0


def test_recency_decays_with_age() -> None:
    memory = _memory()
    fresh = score_memory(
        memory,
        is_relevant=True,
        world_revision=100,
        current_world_revision=100,
        recency_half_life=100.0,
    )
    half_life_old = score_memory(
        memory,
        is_relevant=True,
        world_revision=0,
        current_world_revision=100,
        recency_half_life=100.0,
    )
    very_old = score_memory(
        memory,
        is_relevant=True,
        world_revision=0,
        current_world_revision=1000,
        recency_half_life=100.0,
    )
    assert fresh.breakdown["recency"] == 1.0
    assert half_life_old.breakdown["recency"] == 0.5
    assert very_old.breakdown["recency"] < half_life_old.breakdown["recency"]


def test_recency_never_negative_for_future_revision() -> None:
    # a memory "from the future" relative to current_world_revision
    # (shouldn't happen, but must not blow up or invert the score)
    memory = _memory()
    scored = score_memory(
        memory, is_relevant=True, world_revision=500, current_world_revision=100
    )
    assert scored.breakdown["recency"] == 1.0


def test_rank_memories_orders_by_score_descending() -> None:
    low = score_memory(
        _memory(id="mem_low", salience=0.1),
        is_relevant=True,
        world_revision=0,
        current_world_revision=0,
    )
    high = score_memory(
        _memory(id="mem_high", salience=0.9),
        is_relevant=True,
        world_revision=0,
        current_world_revision=0,
    )
    ranked = rank_memories([low, high])
    assert [s.memory.id for s in ranked] == ["mem_high", "mem_low"]


def test_rank_memories_respects_limit() -> None:
    scored = [
        score_memory(_memory(id=f"mem_{i}", salience=i / 10), is_relevant=True,
                     world_revision=0, current_world_revision=0)
        for i in range(5)
    ]
    ranked = rank_memories(scored, limit=2)
    assert len(ranked) == 2
    assert ranked[0].memory.id == "mem_4"
