"""Implementation Spec 024: conceiving a child, and the family tick that
decides whether a married couple conceives one at all."""

from __future__ import annotations

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from westeros_sim.application.services.family import conceive_child
from westeros_sim.domain.errors import PreconditionError
from westeros_sim.domain.time import GameDate
from westeros_sim.persistence.models.characters import CharacterRow, CharacterStateRow
from westeros_sim.persistence.models.marriages import MarriageRow
from westeros_sim.persistence.models.scheduled_events import ScheduledEventRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction
from westeros_sim.simulation.family import run_family_tick, schedule_next_family_tick
from westeros_sim.simulation.rng import SimulationRNG


def _add_spouse(engine, *, character_id: str, sex: str, house_id: str | None = None) -> None:
    with Session(engine) as session:
        session.add(CharacterRow(id=character_id, name=character_id, sex=sex, house_id=house_id))
        session.flush()
        session.add(
            CharacterStateRow(
                character_id=character_id, alive=True, location_id="dragonstone", health=0.9
            )
        )
        session.commit()


def _add_marriage(engine, *, spouse_a_id: str, spouse_b_id: str) -> str:
    marriage_id = "marriage_1"
    with Session(engine) as session:
        session.add(
            MarriageRow(
                id=marriage_id, spouse_a_id=spouse_a_id, spouse_b_id=spouse_b_id,
                status="married", recorded_year=130, recorded_moon=1, recorded_day=6,
            )
        )
        session.commit()
    return marriage_id


def test_conceive_child_creates_a_new_character(seeded_engine) -> None:
    _add_spouse(seeded_engine, character_id="father", sex="male", house_id="house_targaryen")
    _add_spouse(seeded_engine, character_id="mother", sex="female")

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        child = conceive_child(
            tx, father_id="father", mother_id="mother", location_id="dragonstone",
            sex="male", occurred_on=GameDate(year=130, moon=6, day=1), given_name_roll=0.0,
        )
        tx.commit()
        child_id = child.id

    with Session(seeded_engine) as session:
        row = session.get(CharacterRow, child_id)
        state = session.get(CharacterStateRow, child_id)
        assert row.sex == "male"
        assert row.father_id == "father"
        assert row.mother_id == "mother"
        assert row.house_id == "house_targaryen"  # inherited from the father
        assert row.birth_year == 130
        assert state.alive is True
        assert state.location_id == "dragonstone"


def test_conceive_child_falls_back_to_the_mothers_house(seeded_engine) -> None:
    _add_spouse(seeded_engine, character_id="father", sex="male")  # no house
    _add_spouse(seeded_engine, character_id="mother", sex="female", house_id="house_velaryon")

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        child = conceive_child(
            tx, father_id="father", mother_id="mother", location_id="dragonstone",
            sex="female", occurred_on=GameDate(year=130, moon=6, day=1), given_name_roll=0.0,
        )
        tx.commit()
        child_id = child.id

    with Session(seeded_engine) as session:
        row = session.get(CharacterRow, child_id)
        assert row.house_id == "house_velaryon"


def test_conceive_child_rejects_a_dead_parent(seeded_engine) -> None:
    _add_spouse(seeded_engine, character_id="father", sex="male")
    _add_spouse(seeded_engine, character_id="mother", sex="female")
    with Session(seeded_engine) as session:
        session.get(CharacterStateRow, "father").alive = False
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        with pytest.raises(PreconditionError, match="not alive"):
            conceive_child(
                tx, father_id="father", mother_id="mother", location_id="dragonstone",
                sex="male", occurred_on=GameDate(year=130, moon=6, day=1), given_name_roll=0.0,
            )


def test_family_tick_on_an_unmarried_or_missing_marriage_stops(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        stream = SimulationRNG(1).open_stream("family", world_revision=0)
        events, still_married = run_family_tick(
            tx, "nonexistent", stream=stream, occurred_on=GameDate(year=130, moon=6, day=1)
        )
        assert events == []
        assert still_married is False


def test_family_tick_stops_once_a_spouse_dies(seeded_engine) -> None:
    _add_spouse(seeded_engine, character_id="a", sex="male")
    _add_spouse(seeded_engine, character_id="b", sex="female")
    marriage_id = _add_marriage(seeded_engine, spouse_a_id="a", spouse_b_id="b")
    with Session(seeded_engine) as session:
        session.get(CharacterStateRow, "a").alive = False
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        stream = SimulationRNG(1).open_stream("family", world_revision=0)
        events, still_married = run_family_tick(
            tx, marriage_id, stream=stream, occurred_on=GameDate(year=130, moon=6, day=1)
        )
        assert events == []
        assert still_married is False


def test_family_tick_same_sex_marriage_never_conceives_but_stays_married(seeded_engine) -> None:
    _add_spouse(seeded_engine, character_id="a", sex="female")
    _add_spouse(seeded_engine, character_id="b", sex="female")
    marriage_id = _add_marriage(seeded_engine, spouse_a_id="a", spouse_b_id="b")

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        stream = SimulationRNG(1).open_stream("family", world_revision=0)
        events, still_married = run_family_tick(
            tx, marriage_id, stream=stream, occurred_on=GameDate(year=130, moon=6, day=1)
        )
        assert events == []
        assert still_married is True


def test_family_tick_can_conceive_a_child(seeded_engine) -> None:
    _add_spouse(seeded_engine, character_id="a", sex="male", house_id="house_targaryen")
    _add_spouse(seeded_engine, character_id="b", sex="female")
    marriage_id = _add_marriage(seeded_engine, spouse_a_id="a", spouse_b_id="b")

    # try several campaign seeds until one rolls a conception on the
    # first tick — deterministic RNG means some seeds never will
    for seed in range(20):
        with Session(seeded_engine) as session:
            tx = SqlAlchemyWorldTransaction(session)
            stream = SimulationRNG(seed).open_stream("family", world_revision=0)
            events, still_married = run_family_tick(
                tx, marriage_id, stream=stream, occurred_on=GameDate(year=130, moon=6, day=1)
            )
            assert still_married is True
            if events:
                assert events[0].type == "child_born"
                assert events[0].payload["marriage_id"] == marriage_id
                tx.rollback()
                return
    pytest.fail("no seed in range produced a conception — check CONCEPTION_CHANCE_PER_TICK")


def test_schedule_next_family_tick_is_ninety_days_out(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        schedule_next_family_tick(
            session, after=GameDate(year=130, moon=1, day=1), marriage_id="marriage_1"
        )
        session.commit()

    with Session(seeded_engine) as session:
        [scheduled] = session.execute(
            select(ScheduledEventRow).where(ScheduledEventRow.type == "family_tick")
        ).scalars().all()
        assert (scheduled.execute_year, scheduled.execute_moon, scheduled.execute_day) == (
            130, 4, 1,
        )
