"""Implementation Spec 016: raising an army, marching it (with the
supply/fatigue wear that comes with it), and resolving a battle between
two armies — with and without a dragon on one side."""

from __future__ import annotations

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from westeros_sim.application.services.military import (
    complete_army_arrival,
    get_army,
    list_armies_at_location,
    load_dragon,
    raise_army,
    resolve_battle_between_armies,
    start_army_movement,
)
from westeros_sim.domain.errors import PreconditionError
from westeros_sim.domain.military.model import ArmyComposition
from westeros_sim.domain.time import GameDate
from westeros_sim.persistence.models.dragons import DragonRow, DragonStateRow
from westeros_sim.persistence.models.locations import LocationRow
from westeros_sim.persistence.models.military import ArmyRow
from westeros_sim.persistence.models.routes import RouteRow
from westeros_sim.persistence.models.scheduled_events import ScheduledEventRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction


def test_raise_army_creates_a_fully_ready_army(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        event = raise_army(
            tx,
            army_id="army_targaryen_1",
            owner_house_id="house_targaryen",
            commander_character_id="jacaerys",
            location_id="dragonstone",
            composition=ArmyComposition(levies=1000, knights=50),
        )
        tx.append_event(event)
        tx.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        army = get_army(tx, "army_targaryen_1")
        assert army is not None
        assert army.levies == 1000
        assert army.knights == 50
        assert army.morale == 1.0
        assert army.supplies == 1.0
        assert army.fatigue == 0.0
        assert army.cohesion == 1.0
        assert army.location_id == "dragonstone"
        assert army.destination_id is None


def test_raise_army_rejects_an_empty_composition(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        with pytest.raises(PreconditionError, match="at least one soldier"):
            raise_army(
                tx,
                army_id="army_empty",
                owner_house_id="house_targaryen",
                commander_character_id=None,
                location_id="dragonstone",
                composition=ArmyComposition(),
            )


def test_raise_army_rejects_a_duplicate_id(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        session.add(
            ArmyRow(
                id="army_dup", owner_house_id="house_targaryen",
                location_id="dragonstone", levies=100,
            )
        )
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        with pytest.raises(PreconditionError, match="already exists"):
            raise_army(
                tx,
                army_id="army_dup",
                owner_house_id="house_targaryen",
                commander_character_id=None,
                location_id="dragonstone",
                composition=ArmyComposition(levies=100),
            )


def test_start_army_movement_schedules_arrival_by_ship_not_dragon(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        session.add(
            ArmyRow(
                id="army_1", owner_house_id="house_targaryen", location_id="dragonstone",
                levies=500,
            )
        )
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        event = start_army_movement(tx, army_id="army_1", destination_id="driftmark")
        tx.append_event(event)
        tx.commit()
        assert event.payload["expected_arrival"] == {"year": 130, "moon": 1, "day": 7}

    with Session(seeded_engine) as session:
        army = session.get(ArmyRow, "army_1")
        assert army.destination_id == "driftmark"
        [scheduled] = session.execute(
            select(ScheduledEventRow).where(ScheduledEventRow.type == "army_arrival")
        ).scalars().all()
        assert scheduled.payload == {
            "army_id": "army_1", "origin_id": "dragonstone", "duration_days": 1,
        }


def test_start_army_movement_cannot_use_a_dragon_only_route(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        session.add(LocationRow(id="harrenhal", name="Harrenhal", type="castle"))
        session.add(
            RouteRow(
                id="dragonstone_harrenhal", from_location_id="dragonstone",
                to_location_id="harrenhal", modes=["dragon"], distance=300,
                travel_days={"dragon": 1},
            )
        )
        session.add(
            ArmyRow(
                id="army_1", owner_house_id="house_targaryen", location_id="dragonstone",
                levies=500,
            )
        )
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        with pytest.raises(PreconditionError, match="no marchable route"):
            start_army_movement(tx, army_id="army_1", destination_id="harrenhal")


def test_start_army_movement_rejects_an_army_already_marching(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        session.add(
            ArmyRow(
                id="army_1", owner_house_id="house_targaryen", location_id="dragonstone",
                destination_id="driftmark", levies=500,
            )
        )
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        with pytest.raises(PreconditionError, match="already marching"):
            start_army_movement(tx, army_id="army_1", destination_id="driftmark")


def test_complete_army_arrival_applies_march_wear_and_moves_the_army(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        session.add(
            ArmyRow(
                id="army_1", owner_house_id="house_targaryen", location_id="dragonstone",
                destination_id="driftmark", levies=500, supplies=1.0, fatigue=0.0, morale=1.0,
            )
        )
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        event = complete_army_arrival(
            tx, army_id="army_1", duration_days=4, arrival_date=GameDate(year=130, moon=1, day=10)
        )
        tx.append_event(event)
        tx.commit()

    with Session(seeded_engine) as session:
        army = session.get(ArmyRow, "army_1")
        assert army.location_id == "driftmark"
        assert army.destination_id is None
        assert army.supplies == pytest.approx(1.0 - 0.05 * 4)
        assert army.fatigue == pytest.approx(0.04 * 4)
        assert army.morale == 1.0  # supplies never hit zero, so no starvation penalty


def _seed_two_armies(engine, *, attacker_manpower=1000, defender_manpower=1000) -> None:
    with Session(engine) as session:
        session.add(
            ArmyRow(
                id="attacker", owner_house_id="house_targaryen", location_id="dragonstone",
                levies=attacker_manpower,
            )
        )
        session.add(
            ArmyRow(
                id="defender", owner_house_id="house_velaryon", location_id="dragonstone",
                levies=defender_manpower,
            )
        )
        session.commit()


def test_resolve_battle_reduces_manpower_on_both_sides(seeded_engine) -> None:
    _seed_two_armies(seeded_engine)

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
            commander_capture_roll=1.0,
        )
        for event in events:
            tx.append_event(event)
        tx.commit()
        assert result.winner == "attacker"  # equal power, zero roll favors the attacker

    with Session(seeded_engine) as session:
        attacker = session.get(ArmyRow, "attacker")
        defender = session.get(ArmyRow, "defender")
        # a dead-even fight (margin 0) costs both sides the same base
        # casualty fraction — the winner-takes-fewer-casualties effect
        # only shows up once the fight is lopsided (see test_military_battle.py)
        assert attacker.levies < 1000
        assert defender.levies < 1000
        assert attacker.morale == 1.0  # gained morale, clamped at the ceiling
        assert defender.morale < 1.0


def test_resolve_battle_rejects_armies_of_the_same_house(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        session.add(
            ArmyRow(
                id="a1",
                owner_house_id="house_targaryen",
                location_id="dragonstone",
                levies=100,
            )
        )
        session.add(
            ArmyRow(
                id="a2",
                owner_house_id="house_targaryen",
                location_id="dragonstone",
                levies=100,
            )
        )
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        with pytest.raises(PreconditionError, match="same house"):
            resolve_battle_between_armies(
                tx,
                attacker_army_id="a1",
                defender_army_id="a2",
                attacker_dragon_id=None,
                defender_dragon_id=None,
                battle_random_roll=0.0,
                dragon_wound_rolls={},
                commander_capture_roll=1.0,
            )


def test_resolve_battle_rejects_armies_at_different_locations(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        session.add(
            ArmyRow(
                id="attacker",
                owner_house_id="house_targaryen",
                location_id="dragonstone",
                levies=100,
            )
        )
        session.add(
            ArmyRow(
                id="defender",
                owner_house_id="house_velaryon",
                location_id="driftmark",
                levies=100,
            )
        )
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        with pytest.raises(PreconditionError, match="same location"):
            resolve_battle_between_armies(
                tx,
                attacker_army_id="attacker",
                defender_army_id="defender",
                attacker_dragon_id=None,
                defender_dragon_id=None,
                battle_random_roll=0.0,
                dragon_wound_rolls={},
                commander_capture_roll=1.0,
            )


def test_resolve_battle_rejects_an_army_with_no_soldiers_left(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        session.add(
            ArmyRow(
                id="attacker",
                owner_house_id="house_targaryen",
                location_id="dragonstone",
                levies=0,
            )
        )
        session.add(
            ArmyRow(
                id="defender",
                owner_house_id="house_velaryon",
                location_id="dragonstone",
                levies=100,
            )
        )
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        with pytest.raises(PreconditionError, match="no soldiers left"):
            resolve_battle_between_armies(
                tx,
                attacker_army_id="attacker",
                defender_army_id="defender",
                attacker_dragon_id=None,
                defender_dragon_id=None,
                battle_random_roll=0.0,
                dragon_wound_rolls={},
                commander_capture_roll=1.0,
            )


def _seed_dragon(
    engine, *, dragon_id, rider_character_id, location_id, health=1.0, combat_power=1000.0
) -> None:
    with Session(engine) as session:
        session.add(DragonRow(id=dragon_id, name=dragon_id, rider_character_id=rider_character_id))
        session.flush()
        session.add(
            DragonStateRow(
                dragon_id=dragon_id, alive=True, location_id=location_id,
                combat_power=combat_power, health=health, bond=1.0, experience=1.0,
            )
        )
        session.commit()


def test_a_dragon_can_swing_an_otherwise_losing_fight(seeded_engine) -> None:
    _seed_two_armies(seeded_engine, attacker_manpower=100, defender_manpower=1000)
    _seed_dragon(
        seeded_engine, dragon_id="vermax", rider_character_id="jacaerys", location_id="dragonstone"
    )
    with Session(seeded_engine) as session:
        session.get(ArmyRow, "attacker").commander_character_id = "jacaerys"
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result, events = resolve_battle_between_armies(
            tx,
            attacker_army_id="attacker",
            defender_army_id="defender",
            attacker_dragon_id="vermax",
            defender_dragon_id=None,
            battle_random_roll=0.0,
            dragon_wound_rolls={},
            commander_capture_roll=1.0,
        )
        for event in events:
            tx.append_event(event)
        tx.commit()

    assert result.winner == "attacker"  # a 100-power army alone would be crushed by 1000


def test_a_losing_dragon_can_be_wounded(seeded_engine) -> None:
    # defender's dragon helps, but attacker is still overwhelmingly
    # stronger — the defender loses, and its dragon fought on the losing side
    _seed_two_armies(seeded_engine, attacker_manpower=5000, defender_manpower=100)
    _seed_dragon(
        seeded_engine, dragon_id="vermax", rider_character_id="jacaerys", location_id="dragonstone"
    )
    with Session(seeded_engine) as session:
        session.get(ArmyRow, "defender").commander_character_id = "jacaerys"
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result, events = resolve_battle_between_armies(
            tx,
            attacker_army_id="attacker",
            defender_army_id="defender",
            attacker_dragon_id=None,
            defender_dragon_id="vermax",
            battle_random_roll=0.0,
            dragon_wound_rolls={"vermax": 0.0},  # worst possible roll for the loser
            commander_capture_roll=1.0,
        )
        for event in events:
            tx.append_event(event)
        tx.commit()

    assert result.winner == "attacker"
    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        dragon = load_dragon(tx, "vermax")
        assert dragon.health < 1.0


def test_a_dragon_not_ridden_by_the_armys_commander_cannot_fight(seeded_engine) -> None:
    _seed_two_armies(seeded_engine)
    _seed_dragon(
        seeded_engine, dragon_id="vermax", rider_character_id="jacaerys", location_id="dragonstone"
    )
    # attacker's commander is nobody in particular — not jacaerys

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        with pytest.raises(PreconditionError, match="not ridden by"):
            resolve_battle_between_armies(
                tx,
                attacker_army_id="attacker",
                defender_army_id="defender",
                attacker_dragon_id="vermax",
                defender_dragon_id=None,
                battle_random_roll=0.0,
                dragon_wound_rolls={},
                commander_capture_roll=1.0,
            )


def test_list_armies_at_location_only_returns_armies_there(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        session.add(
            ArmyRow(
                id="a1",
                owner_house_id="house_targaryen",
                location_id="dragonstone",
                levies=100,
            )
        )
        session.add(
            ArmyRow(id="a2", owner_house_id="house_velaryon", location_id="driftmark", levies=100)
        )
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        armies = list_armies_at_location(tx, "dragonstone")
        assert [a.id for a in armies] == ["a1"]
