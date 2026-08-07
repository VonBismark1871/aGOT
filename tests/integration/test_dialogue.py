"""Implementation Spec 021: `speak_to` only records that a conversation
happened — no relationship, knowledge, or memory effect of its own.
Real outcomes still go through make_diplomatic_offer/start_spy_mission/
etc."""

from __future__ import annotations

import pytest
from sqlalchemy.orm import Session

from westeros_sim.application.commands.base import Command, execute_command
from westeros_sim.application.commands.dialogue import SpeakToHandler
from westeros_sim.application.services.relationships import get_relationship
from westeros_sim.domain.errors import PreconditionError
from westeros_sim.persistence.models.characters import CharacterRow, CharacterStateRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction


def _speak(listener_id: str = "corlys", topic: str | None = None) -> Command:
    payload: dict = {"listener_id": listener_id}
    if topic is not None:
        payload["topic"] = topic
    return Command(
        command_id="cmd_speak", type="speak_to", actor_id="jacaerys",
        idempotency_key="idem_speak", payload=payload,
    )


def _add_corlys(engine, *, location_id: str = "dragonstone") -> None:
    with Session(engine) as session:
        session.add(CharacterRow(id="corlys", name="Corlys Velaryon", sex="male", birth_year=53))
        session.flush()
        session.add(
            CharacterStateRow(
                character_id="corlys", alive=True, location_id=location_id, health=0.6
            )
        )
        session.commit()


def test_speak_to_records_a_meeting_event(seeded_engine) -> None:
    _add_corlys(seeded_engine)

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result = execute_command(_speak(topic="the succession"), SpeakToHandler(), tx)
        assert result.status == "success"
        assert result.created_events[0].type == "meeting"
        assert result.created_events[0].payload == {"topic": "the succession"}
        assert set(result.created_events[0].actor_ids) == {"jacaerys", "corlys"}


def test_speak_to_never_changes_relationships(seeded_engine) -> None:
    _add_corlys(seeded_engine)

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        execute_command(_speak(), SpeakToHandler(), tx)

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        assert get_relationship(tx, "corlys", "jacaerys") is None
        assert get_relationship(tx, "jacaerys", "corlys") is None


def test_speak_to_without_a_topic_is_fine(seeded_engine) -> None:
    _add_corlys(seeded_engine)

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result = execute_command(_speak(), SpeakToHandler(), tx)
        assert result.status == "success"
        assert result.created_events[0].payload == {}


def test_speak_to_rejects_a_listener_at_a_different_location(seeded_engine) -> None:
    _add_corlys(seeded_engine, location_id="driftmark")

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        with pytest.raises(PreconditionError, match="not at the same location"):
            execute_command(_speak(), SpeakToHandler(), tx)


def test_speak_to_rejects_a_dead_listener(seeded_engine) -> None:
    _add_corlys(seeded_engine)
    with Session(seeded_engine) as session:
        state = session.get(CharacterStateRow, "corlys")
        state.alive = False
        state.location_id = None
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        with pytest.raises(PreconditionError, match="not alive"):
            execute_command(_speak(), SpeakToHandler(), tx)


def test_speak_to_yourself_is_rejected(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        with pytest.raises(PreconditionError, match="yourself"):
            execute_command(_speak(listener_id="jacaerys"), SpeakToHandler(), tx)
