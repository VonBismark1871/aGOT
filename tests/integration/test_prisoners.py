"""Implementation Spec 023: a battle capturing a routed loser's commander,
and `release_prisoner` — the release side of the same `character_state.
held_by_house_id` field, real prisoner exchange for `make_diplomatic_
offer`'s `prisoner_released` term."""

from __future__ import annotations

import pytest
from sqlalchemy.orm import Session

from westeros_sim.application.services.military import resolve_battle_between_armies
from westeros_sim.application.services.prisoners import release_prisoner
from westeros_sim.domain.errors import PreconditionError
from westeros_sim.domain.events import Event
from westeros_sim.domain.time import GameDate
from westeros_sim.persistence.models.characters import CharacterStateRow
from westeros_sim.persistence.models.military import ArmyRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction


def _event(id_suffix: str = "1") -> Event:
    return Event(
        id=f"evt_prisoners_{id_suffix}",
        type="diplomatic_agreement",
        occurred_on=GameDate(year=130, moon=1, day=6),
    )


def _seed_lopsided_armies(engine, *, loser_commander_id: str) -> None:
    with Session(engine) as session:
        session.add(
            ArmyRow(
                id="attacker", owner_house_id="house_targaryen", location_id="dragonstone",
                levies=5000,
            )
        )
        session.add(
            ArmyRow(
                id="defender", owner_house_id="house_velaryon", location_id="dragonstone",
                levies=100, commander_character_id=loser_commander_id,
            )
        )
        session.commit()


def test_a_routed_commander_can_be_captured(seeded_engine) -> None:
    _seed_lopsided_armies(seeded_engine, loser_commander_id="jacaerys")

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result, events = resolve_battle_between_armies(
            tx,
            attacker_army_id="attacker",
            defender_army_id="defender",
            attacker_dragon_id=None,
            defender_dragon_id=None,
            battle_random_roll=0.0,
            dragon_wound_rolls={},
            commander_capture_roll=0.0,  # guaranteed capture if a rout occurred
        )
        for event in events:
            tx.append_event(event)
        tx.commit()

    assert result.winner == "attacker"
    assert result.loser_routed is True

    with Session(seeded_engine) as session:
        state = session.get(CharacterStateRow, "jacaerys")
        assert state.held_by_house_id == "house_targaryen"

    assert len(events) == 2
    assert events[1].type == "commander_captured"
    assert events[1].payload["held_by_house_id"] == "house_targaryen"


def test_an_orderly_retreat_never_captures_the_commander(seeded_engine) -> None:
    # a close fight (small casualty margin) never crosses the rout
    # threshold, so no capture is even attempted regardless of the roll
    with Session(seeded_engine) as session:
        session.add(
            ArmyRow(
                id="attacker", owner_house_id="house_targaryen", location_id="dragonstone",
                levies=105,
            )
        )
        session.add(
            ArmyRow(
                id="defender", owner_house_id="house_velaryon", location_id="dragonstone",
                levies=100, commander_character_id="jacaerys",
            )
        )
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result, events = resolve_battle_between_armies(
            tx,
            attacker_army_id="attacker",
            defender_army_id="defender",
            attacker_dragon_id=None,
            defender_dragon_id=None,
            battle_random_roll=0.0,
            dragon_wound_rolls={},
            commander_capture_roll=0.0,
        )
        for event in events:
            tx.append_event(event)
        tx.commit()

    assert result.loser_routed is False
    assert len(events) == 1

    with Session(seeded_engine) as session:
        state = session.get(CharacterStateRow, "jacaerys")
        assert state.held_by_house_id is None


def test_release_prisoner_clears_custody(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        state = session.get(CharacterStateRow, "jacaerys")
        state.held_by_house_id = "house_targaryen"
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        event = _event()
        tx.append_event(event)
        release_prisoner(
            tx, character_id="jacaerys", releasing_house_id="house_targaryen",
            source_event=event,
        )
        tx.commit()

    with Session(seeded_engine) as session:
        state = session.get(CharacterStateRow, "jacaerys")
        assert state.held_by_house_id is None


def test_release_prisoner_rejects_a_house_that_does_not_hold_them(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        state = session.get(CharacterStateRow, "jacaerys")
        state.held_by_house_id = "house_targaryen"
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        event = _event()
        tx.append_event(event)
        with pytest.raises(PreconditionError, match="does not hold"):
            release_prisoner(
                tx, character_id="jacaerys", releasing_house_id="house_velaryon",
                source_event=event,
            )
