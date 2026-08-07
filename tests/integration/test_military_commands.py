"""Implementation Spec 016: the `raise_army`, `move_army`, and
`engage_battle` commands, plus `advance_time` completing an
`"army_arrival"` scheduled event — the command-level equivalent of
`test_military.py`'s direct service calls."""

from __future__ import annotations

from sqlalchemy.orm import Session

from westeros_sim.application.commands.advance_time import AdvanceTimeHandler
from westeros_sim.application.commands.base import Command, execute_command
from westeros_sim.application.commands.military import (
    EngageBattleHandler,
    MoveArmyHandler,
    RaiseArmyHandler,
)
from westeros_sim.persistence.models.military import ArmyRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction


def _raise_army(**payload) -> Command:
    return Command(
        command_id="cmd_raise",
        type="raise_army",
        actor_id="jacaerys",
        idempotency_key="idem_raise",
        payload=payload,
    )


def _move_army(**payload) -> Command:
    return Command(
        command_id="cmd_move",
        type="move_army",
        actor_id="jacaerys",
        idempotency_key="idem_move",
        payload=payload,
    )


def _engage(**payload) -> Command:
    return Command(
        command_id="cmd_engage",
        type="engage_battle",
        actor_id="jacaerys",
        idempotency_key="idem_engage",
        payload=payload,
    )


def _advance(**payload) -> Command:
    return Command(
        command_id="cmd_advance",
        type="advance_time",
        actor_id="jacaerys",
        idempotency_key="idem_advance",
        payload=payload,
    )


def test_raise_army_command_creates_an_army(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result = execute_command(
            _raise_army(
                army_id="army_1",
                owner_house_id="house_targaryen",
                commander_character_id="jacaerys",
                location_id="dragonstone",
                composition={"levies": 500, "knights": 20},
            ),
            RaiseArmyHandler(),
            tx,
        )
        assert result.status == "success"

    with Session(seeded_engine) as session:
        army = session.get(ArmyRow, "army_1")
        assert army is not None
        assert army.levies == 500
        assert army.knights == 20


def test_move_army_command_then_advance_time_arrives(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        execute_command(
            _raise_army(
                army_id="army_1", owner_house_id="house_targaryen",
                commander_character_id=None, location_id="dragonstone",
                composition={"levies": 500},
            ),
            RaiseArmyHandler(),
            tx,
        )

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result = execute_command(
            _move_army(army_id="army_1", destination_id="driftmark"), MoveArmyHandler(), tx
        )
        assert result.status == "success"

    with Session(seeded_engine) as session:
        army = session.get(ArmyRow, "army_1")
        assert army.destination_id == "driftmark"
        assert army.location_id == "dragonstone"  # not moved yet

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result = execute_command(_advance(days=1), AdvanceTimeHandler(), tx)
        assert result.status == "success"
        assert result.created_events[0].type == "army_arrived"

    with Session(seeded_engine) as session:
        army = session.get(ArmyRow, "army_1")
        assert army.location_id == "driftmark"
        assert army.destination_id is None
        assert army.supplies < 1.0  # marching cost something


def test_engage_battle_command_resolves_deterministically(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        session.add(
            ArmyRow(
                id="attacker", owner_house_id="house_targaryen", location_id="dragonstone",
                levies=1000,
            )
        )
        session.add(
            ArmyRow(
                id="defender", owner_house_id="house_velaryon", location_id="dragonstone",
                levies=100,
            )
        )
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result = execute_command(
            _engage(attacker_army_id="attacker", defender_army_id="defender"),
            EngageBattleHandler(),
            tx,
        )
        assert result.status == "success"
        assert result.created_events[0].type == "battle_resolved"
        assert result.created_events[0].payload["winner"] == "attacker"

    with Session(seeded_engine) as session:
        attacker = session.get(ArmyRow, "attacker")
        defender = session.get(ArmyRow, "defender")
        assert attacker.levies < 1000
        assert defender.levies < 100
