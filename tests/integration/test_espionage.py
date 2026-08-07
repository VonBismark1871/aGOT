"""Implementation Spec 019: starting a spy mission and the tick that
advances it — 5 of §38's 7 objectives get a real completion effect;
`intercept_letters`/`recruit_agent` are rejected outright rather than
faked."""

from __future__ import annotations

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from westeros_sim.application.commands.advance_time import AdvanceTimeHandler
from westeros_sim.application.commands.base import Command, execute_command
from westeros_sim.application.commands.espionage import StartSpyMissionHandler
from westeros_sim.application.services.espionage import get_mission, start_spy_mission
from westeros_sim.application.services.secrets import get_secret_knowledge
from westeros_sim.domain.errors import PreconditionError
from westeros_sim.domain.time import GameDate
from westeros_sim.persistence.models.characters import CharacterRow, CharacterStateRow
from westeros_sim.persistence.models.espionage import SpyMissionRow
from westeros_sim.persistence.models.military import ArmyRow
from westeros_sim.persistence.models.rumors import RumorRow
from westeros_sim.persistence.models.scheduled_events import ScheduledEventRow
from westeros_sim.persistence.models.secrets import SecretRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction
from westeros_sim.simulation.espionage import run_mission_tick


def _add_character(engine, character_id: str, *, house_id: str | None = None) -> None:
    with Session(engine) as session:
        session.add(
            CharacterRow(
                id=character_id, name=character_id, sex="female", birth_year=100,
                house_id=house_id,
            )
        )
        session.flush()
        session.add(
            CharacterStateRow(
                character_id=character_id, alive=True, location_id="dragonstone", health=0.8
            )
        )
        session.commit()


def test_start_spy_mission_creates_the_mission(seeded_engine) -> None:
    _add_character(seeded_engine, "mysaria")
    _add_character(seeded_engine, "aemond", house_id="house_targaryen")

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        event = start_spy_mission(
            tx, mission_id="mission_1", sponsor_id="jacaerys", agent_id="mysaria",
            objective="observe_person", target_id="aemond",
        )
        tx.append_event(event)
        tx.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        mission = get_mission(tx, "mission_1")
        assert mission is not None
        assert mission.sponsor_id == "jacaerys"
        assert mission.agent_id == "mysaria"
        assert mission.objective == "observe_person"
        assert mission.status == "active"


def test_unsupported_objectives_are_rejected(seeded_engine) -> None:
    _add_character(seeded_engine, "mysaria")

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        with pytest.raises(PreconditionError, match="isn't supported yet"):
            start_spy_mission(
                tx, mission_id="mission_1", sponsor_id="jacaerys", agent_id="mysaria",
                objective="recruit_agent", target_id="whoever",
            )


def test_cannot_be_your_own_agent(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        with pytest.raises(PreconditionError, match="own agent"):
            start_spy_mission(
                tx, mission_id="mission_1", sponsor_id="jacaerys", agent_id="jacaerys",
                objective="observe_person", target_id="jacaerys",
            )


def test_discover_army_requires_a_known_army(seeded_engine) -> None:
    _add_character(seeded_engine, "mysaria")

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        with pytest.raises(PreconditionError, match="unknown army"):
            start_spy_mission(
                tx, mission_id="mission_1", sponsor_id="jacaerys", agent_id="mysaria",
                objective="discover_army", target_id="nonexistent_army",
            )


def test_discover_secret_requires_a_known_secret(seeded_engine) -> None:
    _add_character(seeded_engine, "mysaria")

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        with pytest.raises(PreconditionError, match="unknown secret"):
            start_spy_mission(
                tx, mission_id="mission_1", sponsor_id="jacaerys", agent_id="mysaria",
                objective="discover_secret", target_id="nonexistent_secret",
            )


def test_spread_rumor_requires_a_known_location_and_rumor_fields(seeded_engine) -> None:
    _add_character(seeded_engine, "mysaria")

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        with pytest.raises(PreconditionError, match="unknown location"):
            start_spy_mission(
                tx, mission_id="mission_1", sponsor_id="jacaerys", agent_id="mysaria",
                objective="spread_rumor", target_id="nowhere",
                rumor_subject_id="corlys", rumor_predicate="alive", rumor_value=False,
            )

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        with pytest.raises(PreconditionError, match="needs rumor_subject_id"):
            start_spy_mission(
                tx, mission_id="mission_1", sponsor_id="jacaerys", agent_id="mysaria",
                objective="spread_rumor", target_id="driftmark",
            )


def test_run_mission_tick_exposes_on_a_low_roll(seeded_engine) -> None:
    _add_character(seeded_engine, "mysaria")
    _add_character(seeded_engine, "aemond", house_id="house_targaryen")

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        event = start_spy_mission(
            tx, mission_id="mission_1", sponsor_id="jacaerys", agent_id="mysaria",
            objective="observe_person", target_id="aemond",
        )
        tx.append_event(event)
        tx.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        events = run_mission_tick(
            tx, "mission_1", exposure_roll=0.0, capture_roll=1.0,
            occurred_on=GameDate(year=130, moon=1, day=11),
        )
        tx.commit()
        assert [e.type for e in events] == ["spy_mission_exposed"]

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        mission = get_mission(tx, "mission_1")
        assert mission.status == "exposed"


def test_exposed_agent_can_be_captured_on_a_low_capture_roll(seeded_engine) -> None:
    _add_character(seeded_engine, "mysaria")
    _add_character(seeded_engine, "aemond", house_id="house_targaryen")

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        event = start_spy_mission(
            tx, mission_id="mission_1", sponsor_id="jacaerys", agent_id="mysaria",
            objective="observe_person", target_id="aemond",
        )
        tx.append_event(event)
        tx.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        events = run_mission_tick(
            tx, "mission_1", exposure_roll=0.0, capture_roll=0.0,
            occurred_on=GameDate(year=130, moon=1, day=11),
        )
        tx.commit()
        assert {e.type for e in events} == {"spy_mission_exposed", "spy_captured"}

    with Session(seeded_engine) as session:
        state = session.get(CharacterStateRow, "mysaria")
        assert state.held_by_house_id == "house_targaryen"


def test_exposed_agent_is_not_captured_on_a_high_capture_roll(seeded_engine) -> None:
    _add_character(seeded_engine, "mysaria")
    _add_character(seeded_engine, "aemond", house_id="house_targaryen")

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        event = start_spy_mission(
            tx, mission_id="mission_1", sponsor_id="jacaerys", agent_id="mysaria",
            objective="observe_person", target_id="aemond",
        )
        tx.append_event(event)
        tx.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        events = run_mission_tick(
            tx, "mission_1", exposure_roll=0.0, capture_roll=0.99,
            occurred_on=GameDate(year=130, moon=1, day=11),
        )
        tx.commit()
        assert [e.type for e in events] == ["spy_mission_exposed"]

    with Session(seeded_engine) as session:
        state = session.get(CharacterStateRow, "mysaria")
        assert state.held_by_house_id is None


def _force_mission_progress(engine, mission_id: str, progress: float) -> None:
    with Session(engine) as session:
        row = session.get(SpyMissionRow, mission_id)
        row.progress = progress
        session.commit()


def test_discover_secret_success_reveals_the_secret_to_the_sponsor(seeded_engine) -> None:
    _add_character(seeded_engine, "mysaria")
    with Session(seeded_engine) as session:
        session.add(
            SecretRow(
                id="secret_1", subject_id="jacaerys", predicate="funds_pirates", value=True,
                description="Jacaerys secretly funds pirates.",
            )
        )
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        event = start_spy_mission(
            tx, mission_id="mission_1", sponsor_id="jacaerys", agent_id="mysaria",
            objective="discover_secret", target_id="secret_1",
        )
        tx.append_event(event)
        tx.commit()

    _force_mission_progress(seeded_engine, "mission_1", 0.9)

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        events = run_mission_tick(
            tx, "mission_1", exposure_roll=1.0, capture_roll=1.0,
            occurred_on=GameDate(year=130, moon=1, day=11),
        )
        tx.commit()
        assert [e.type for e in events] == ["spy_mission_succeeded"]
        assert events[0].payload["value"] is True

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        knowledge = get_secret_knowledge(tx, secret_id="secret_1", character_id="jacaerys")
        assert knowledge is not None
        assert knowledge.confidence > 0.5


def test_observe_person_success_reveals_a_snapshot(seeded_engine) -> None:
    _add_character(seeded_engine, "mysaria")
    _add_character(seeded_engine, "aemond", house_id="house_targaryen")

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        event = start_spy_mission(
            tx, mission_id="mission_1", sponsor_id="jacaerys", agent_id="mysaria",
            objective="observe_person", target_id="aemond",
        )
        tx.append_event(event)
        tx.commit()

    _force_mission_progress(seeded_engine, "mission_1", 0.9)

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        events = run_mission_tick(
            tx, "mission_1", exposure_roll=1.0, capture_roll=1.0,
            occurred_on=GameDate(year=130, moon=1, day=11),
        )
        tx.commit()
        assert events[0].payload["character_id"] == "aemond"
        assert events[0].payload["location_id"] == "dragonstone"
        assert events[0].payload["alive"] is True


def test_discover_army_success_reveals_composition(seeded_engine) -> None:
    _add_character(seeded_engine, "mysaria")
    with Session(seeded_engine) as session:
        session.add(
            ArmyRow(
                id="army_1", owner_house_id="house_hightower", location_id="driftmark",
                levies=500, knights=10,
            )
        )
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        event = start_spy_mission(
            tx, mission_id="mission_1", sponsor_id="jacaerys", agent_id="mysaria",
            objective="discover_army", target_id="army_1",
        )
        tx.append_event(event)
        tx.commit()

    _force_mission_progress(seeded_engine, "mission_1", 0.9)

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        events = run_mission_tick(
            tx, "mission_1", exposure_roll=1.0, capture_roll=1.0,
            occurred_on=GameDate(year=130, moon=1, day=11),
        )
        tx.commit()
        assert events[0].payload["composition"]["levies"] == 500
        assert events[0].payload["composition"]["knights"] == 10


def test_sabotage_success_reduces_supplies_and_morale(seeded_engine) -> None:
    _add_character(seeded_engine, "mysaria")
    with Session(seeded_engine) as session:
        session.add(
            ArmyRow(
                id="army_1", owner_house_id="house_hightower", location_id="driftmark",
                levies=500, supplies=1.0, morale=1.0,
            )
        )
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        event = start_spy_mission(
            tx, mission_id="mission_1", sponsor_id="jacaerys", agent_id="mysaria",
            objective="sabotage", target_id="army_1",
        )
        tx.append_event(event)
        tx.commit()

    _force_mission_progress(seeded_engine, "mission_1", 0.9)

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        run_mission_tick(
            tx, "mission_1", exposure_roll=1.0, capture_roll=1.0,
            occurred_on=GameDate(year=130, moon=1, day=11),
        )
        tx.commit()

    with Session(seeded_engine) as session:
        army = session.get(ArmyRow, "army_1")
        assert army.supplies < 1.0
        assert army.morale < 1.0


def test_spread_rumor_success_creates_a_rumor_at_the_location(seeded_engine) -> None:
    _add_character(seeded_engine, "mysaria")

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        event = start_spy_mission(
            tx, mission_id="mission_1", sponsor_id="jacaerys", agent_id="mysaria",
            objective="spread_rumor", target_id="driftmark",
            rumor_subject_id="jacaerys", rumor_predicate="dead", rumor_value=True,
        )
        tx.append_event(event)
        tx.commit()

    _force_mission_progress(seeded_engine, "mission_1", 0.9)

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        run_mission_tick(
            tx, "mission_1", exposure_roll=1.0, capture_roll=1.0,
            occurred_on=GameDate(year=130, moon=1, day=11),
        )
        tx.commit()

    with Session(seeded_engine) as session:
        [rumor] = session.execute(select(RumorRow)).scalars().all()
        assert rumor.subject_id == "jacaerys"
        assert rumor.predicate == "dead"
        assert rumor.value is True
        assert rumor.location_id == "driftmark"


def test_start_spy_mission_command_schedules_the_first_tick(seeded_engine) -> None:
    _add_character(seeded_engine, "mysaria")
    _add_character(seeded_engine, "aemond", house_id="house_targaryen")

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        command = Command(
            command_id="cmd_mission", type="start_spy_mission", actor_id="jacaerys",
            idempotency_key="idem_mission",
            payload={
                "mission_id": "mission_1", "agent_id": "mysaria",
                "objective": "observe_person", "target_id": "aemond",
            },
        )
        result = execute_command(command, StartSpyMissionHandler(), tx)
        assert result.status == "success"

    with Session(seeded_engine) as session:
        [scheduled] = session.execute(
            select(ScheduledEventRow).where(ScheduledEventRow.type == "mission_tick")
        ).scalars().all()
        assert scheduled.payload == {"mission_id": "mission_1"}


def test_advance_time_eventually_resolves_an_active_mission(seeded_engine) -> None:
    _add_character(seeded_engine, "mysaria")
    _add_character(seeded_engine, "aemond", house_id="house_targaryen")

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        command = Command(
            command_id="cmd_mission", type="start_spy_mission", actor_id="jacaerys",
            idempotency_key="idem_mission",
            payload={
                "mission_id": "mission_1", "agent_id": "mysaria",
                "objective": "observe_person", "target_id": "aemond",
            },
        )
        execute_command(command, StartSpyMissionHandler(), tx)

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        command = Command(
            command_id="cmd_advance", type="advance_time", actor_id="jacaerys",
            idempotency_key="idem_advance", payload={"days": 60},
        )
        result = execute_command(command, AdvanceTimeHandler(), tx)
        assert result.status == "success"

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        mission = get_mission(tx, "mission_1")
        assert mission.status != "active"
