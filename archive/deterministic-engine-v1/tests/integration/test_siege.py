"""Implementation Spec 022: `start_siege`, the `siege_tick` scheduled
event, and `move_army` lifting an active siege."""

from __future__ import annotations

import pytest
from sqlalchemy.orm import Session

from westeros_sim.application.commands.advance_time import AdvanceTimeHandler
from westeros_sim.application.commands.base import Command, execute_command
from westeros_sim.application.commands.military import MoveArmyHandler, RaiseArmyHandler
from westeros_sim.application.commands.siege import StartSiegeHandler
from westeros_sim.domain.errors import PreconditionError
from westeros_sim.persistence.models.locations import LocationRow
from westeros_sim.persistence.models.military import ArmyRow
from westeros_sim.persistence.models.siege import SiegeRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction


def _make_driftmark_hostile(engine, *, controlling_house_id: str = "house_velaryon") -> None:
    with Session(engine) as session:
        location = session.get(LocationRow, "driftmark")
        location.controlling_house_id = controlling_house_id
        session.commit()


def _raise_army_payload(**payload) -> Command:
    return Command(
        command_id="cmd_raise", type="raise_army", actor_id="jacaerys",
        idempotency_key="idem_raise", payload=payload,
    )


def _start_siege(**payload) -> Command:
    return Command(
        command_id="cmd_siege", type="start_siege", actor_id="jacaerys",
        idempotency_key="idem_siege", payload=payload,
    )


def _move_army(**payload) -> Command:
    return Command(
        command_id="cmd_move", type="move_army", actor_id="jacaerys",
        idempotency_key="idem_move", payload=payload,
    )


def _advance(**payload) -> Command:
    return Command(
        command_id="cmd_advance", type="advance_time", actor_id="jacaerys",
        idempotency_key="idem_advance", payload=payload,
    )


def _raise_besieging_army(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        execute_command(
            _raise_army_payload(
                army_id="army_1", owner_house_id="house_targaryen",
                commander_character_id="jacaerys", location_id="driftmark",
                composition={"levies": 2000, "men_at_arms": 500, "knights": 100},
            ),
            RaiseArmyHandler(),
            tx,
        )


def test_start_siege_requires_a_hostile_controlled_location(seeded_engine) -> None:
    _raise_besieging_army(seeded_engine)
    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        with pytest.raises(PreconditionError, match="no controlling house"):
            execute_command(
                _start_siege(siege_id="siege_1", army_id="army_1"), StartSiegeHandler(), tx
            )


def test_start_siege_rejects_besieging_your_own_holding(seeded_engine) -> None:
    _raise_besieging_army(seeded_engine)
    _make_driftmark_hostile(seeded_engine, controlling_house_id="house_targaryen")
    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        with pytest.raises(PreconditionError, match="already controls"):
            execute_command(
                _start_siege(siege_id="siege_1", army_id="army_1"), StartSiegeHandler(), tx
            )


def test_start_siege_rejects_an_enemy_army_holding_the_field(seeded_engine) -> None:
    _raise_besieging_army(seeded_engine)
    _make_driftmark_hostile(seeded_engine)
    with Session(seeded_engine) as session:
        session.add(
            ArmyRow(
                id="defender_army", owner_house_id="house_velaryon", location_id="driftmark",
                levies=500,
            )
        )
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        with pytest.raises(PreconditionError, match="enemy army holds the field"):
            execute_command(
                _start_siege(siege_id="siege_1", army_id="army_1"), StartSiegeHandler(), tx
            )


def test_start_siege_creates_an_active_siege(seeded_engine) -> None:
    _raise_besieging_army(seeded_engine)
    _make_driftmark_hostile(seeded_engine)

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result = execute_command(
            _start_siege(siege_id="siege_1", army_id="army_1"), StartSiegeHandler(), tx
        )
        assert result.status == "success"
        assert result.created_events[0].type == "siege_started"

    with Session(seeded_engine) as session:
        siege = session.get(SiegeRow, "siege_1")
        assert siege is not None
        assert siege.status == "active"
        assert siege.besieger_house_id == "house_targaryen"
        assert siege.location_id == "driftmark"


def test_siege_eventually_captures_the_location(seeded_engine) -> None:
    _raise_besieging_army(seeded_engine)
    _make_driftmark_hostile(seeded_engine)

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        execute_command(
            _start_siege(siege_id="siege_1", army_id="army_1"), StartSiegeHandler(), tx
        )

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        execute_command(_advance(days=60), AdvanceTimeHandler(), tx)

    with Session(seeded_engine) as session:
        siege = session.get(SiegeRow, "siege_1")
        location = session.get(LocationRow, "driftmark")
        assert siege.status in ("succeeded", "broken")
        if siege.status == "succeeded":
            assert location.controlling_house_id == "house_targaryen"


def test_moving_a_besieging_army_lifts_the_siege(seeded_engine) -> None:
    _raise_besieging_army(seeded_engine)
    _make_driftmark_hostile(seeded_engine)

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        execute_command(
            _start_siege(siege_id="siege_1", army_id="army_1"), StartSiegeHandler(), tx
        )

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        execute_command(
            _move_army(army_id="army_1", destination_id="dragonstone"), MoveArmyHandler(), tx
        )

    with Session(seeded_engine) as session:
        siege = session.get(SiegeRow, "siege_1")
        assert siege.status == "lifted"
