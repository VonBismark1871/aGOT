"""Implementation Spec 012: memories are subjective interpretations of
events, and retrieval is a real, working weighted score — not a vector
database (§18). Reproduces §17's own example: Corlys and Baela remember
the same event differently."""

from __future__ import annotations

from sqlalchemy.orm import Session

from westeros_sim.application.services.memory import (
    form_memory,
    list_memories,
    retrieve_relevant_memories,
)
from westeros_sim.application.services.relationships import apply_relationship_change
from westeros_sim.domain.events import Event
from westeros_sim.domain.time import GameDate
from westeros_sim.persistence.models.characters import CharacterRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction


def _refusal_event(id_suffix: str = "refusal") -> Event:
    return Event(
        id=f"evt_{id_suffix}",
        type="diplomatic_refusal",
        occurred_on=GameDate(year=130, moon=1, day=6),
        actor_ids=("jacaerys", "corlys"),
    )


def _seed_second_and_third_character(engine) -> None:
    with Session(engine) as session:
        session.add(CharacterRow(id="corlys", name="Corlys Velaryon", sex="male"))
        session.add(CharacterRow(id="baela", name="Baela Targaryen", sex="female"))
        session.commit()


def test_two_characters_remember_the_same_event_differently(seeded_engine) -> None:
    _seed_second_and_third_character(seeded_engine)

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        event = _refusal_event()
        tx.append_event(event)

        form_memory(
            tx,
            source_event=event,
            character_id="corlys",
            interpretation="Jace humiliated me publicly.",
            salience=0.91,
            valence=-0.74,
            confidence=1.0,
        )
        form_memory(
            tx,
            source_event=event,
            character_id="baela",
            interpretation="Jace resisted political pressure.",
            salience=0.6,
            valence=0.34,
            confidence=0.9,
        )
        tx.commit()

    with Session(seeded_engine) as session:
        [corlys_memory] = list_memories(session, "corlys")
        [baela_memory] = list_memories(session, "baela")

        assert corlys_memory.event_id == baela_memory.event_id == "evt_refusal"
        assert corlys_memory.interpretation == "Jace humiliated me publicly."
        assert corlys_memory.valence < 0
        assert baela_memory.interpretation == "Jace resisted political pressure."
        assert baela_memory.valence > 0


def test_retrieval_prefers_relevant_salient_recent_memories(seeded_engine) -> None:
    _seed_second_and_third_character(seeded_engine)

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)

        about_jace = _refusal_event("about_jace")
        tx.append_event(about_jace)
        form_memory(
            tx,
            source_event=about_jace,
            character_id="corlys",
            interpretation="Jace humiliated me publicly.",
            salience=0.91,
            valence=-0.74,
            confidence=1.0,
        )

        unrelated = Event(
            id="evt_unrelated",
            type="travel_arrived",
            occurred_on=GameDate(year=130, moon=1, day=6),
            actor_ids=("baela",),
        )
        tx.append_event(unrelated)
        form_memory(
            tx,
            source_event=unrelated,
            character_id="corlys",
            interpretation="Baela arrived somewhere, unremarkably.",
            salience=0.1,
            valence=0.0,
            confidence=0.5,
        )
        tx.commit()
        current_revision = tx.world_revision

    with Session(seeded_engine) as session:
        ranked = retrieve_relevant_memories(
            session,
            "corlys",
            current_world_revision=current_revision,
            about_character_id="jacaerys",
        )
        assert [s.memory.interpretation for s in ranked] == [
            "Jace humiliated me publicly.",
            "Baela arrived somewhere, unremarkably.",
        ]
        assert ranked[0].breakdown["relevance"] == 1.0
        assert ranked[1].breakdown["relevance"] == 0.0


def test_relationship_weight_boosts_emotionally_charged_memories(seeded_engine) -> None:
    """§18's own point: a betrayal from someone the rememberer already
    resents should surface more readily than an equally salient memory of
    someone they feel nothing about."""
    _seed_second_and_third_character(seeded_engine)

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)

        resented_event = Event(
            id="evt_resented",
            type="diplomatic_refusal",
            occurred_on=GameDate(year=130, moon=1, day=6),
            actor_ids=("corlys", "baela"),
        )
        tx.append_event(resented_event)
        form_memory(
            tx,
            source_event=resented_event,
            character_id="corlys",
            interpretation="Baela sided against me.",
            salience=0.5,
            valence=-0.5,
            confidence=1.0,
        )
        apply_relationship_change(
            tx,
            source_event=resented_event,
            subject_id="corlys",
            object_id="baela",
            dimension="resentment",
            delta=80.0,
            reason="Baela sided against Corlys.",
        )

        neutral_event = Event(
            id="evt_neutral",
            type="diplomatic_refusal",
            occurred_on=GameDate(year=130, moon=1, day=6),
            actor_ids=("corlys", "jacaerys"),
        )
        tx.append_event(neutral_event)
        form_memory(
            tx,
            source_event=neutral_event,
            character_id="corlys",
            interpretation="Jace also disagreed, unremarkably.",
            salience=0.5,
            valence=-0.5,
            confidence=1.0,
        )
        tx.commit()
        current_revision = tx.world_revision

    with Session(seeded_engine) as session:
        ranked_about_baela = retrieve_relevant_memories(
            session,
            "corlys",
            current_world_revision=current_revision,
            about_character_id="baela",
        )
        ranked_about_jace = retrieve_relevant_memories(
            session,
            "corlys",
            current_world_revision=current_revision,
            about_character_id="jacaerys",
        )
        assert ranked_about_baela[0].breakdown["relationship"] > 0.0
        assert ranked_about_jace[0].breakdown["relationship"] == 0.0
        assert ranked_about_baela[0].score > ranked_about_jace[0].score
