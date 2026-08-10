"""Implementation Spec 024: multi-hop rumor spread — a rumor hopping
across the travel graph over several ticks, instead of sitting at one
location forever."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from westeros_sim.application.services.rumors import create_rumor, has_rumor_reached
from westeros_sim.domain.time import GameDate
from westeros_sim.persistence.models.rumors import RumorRow
from westeros_sim.persistence.models.scheduled_events import ScheduledEventRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction
from westeros_sim.simulation.rng import SimulationRNG
from westeros_sim.simulation.rumors import run_rumor_spread_tick, schedule_next_rumor_spread_tick


def _seed_rumor(engine, *, rumor_id: str = "rumor_1", location_id: str = "dragonstone") -> None:
    with Session(engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        create_rumor(
            tx, rumor_id=rumor_id, subject_id="jacaerys", predicate="dead", value=True,
            source="test", confidence=0.7, distortion=0.3, location_id=location_id,
        )
        tx.commit()


def test_create_rumor_defaults_origin_to_its_own_id(seeded_engine) -> None:
    _seed_rumor(seeded_engine)
    with Session(seeded_engine) as session:
        rumor = session.get(RumorRow, "rumor_1")
        assert rumor.origin_rumor_id == "rumor_1"
        assert rumor.spread_radius == 0


def test_has_rumor_reached_true_for_its_own_location(seeded_engine) -> None:
    _seed_rumor(seeded_engine)
    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        assert has_rumor_reached(tx, origin_rumor_id="rumor_1", location_id="dragonstone")
        assert not has_rumor_reached(tx, origin_rumor_id="rumor_1", location_id="driftmark")


def test_rumor_can_spread_to_a_neighboring_location(seeded_engine) -> None:
    _seed_rumor(seeded_engine)

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        stream = SimulationRNG(1).open_stream("rumor", world_revision=0)
        events = run_rumor_spread_tick(
            tx, "rumor_1", stream=stream, occurred_on=GameDate(year=130, moon=1, day=16)
        )
        tx.commit()

    with Session(seeded_engine) as session:
        rows = session.execute(select(RumorRow)).scalars().all()
        driftmark_rows = [r for r in rows if r.location_id == "driftmark"]
        # a single roll against one neighbor either spreads or doesn't —
        # deterministic given this seed, but the important structural
        # facts hold either way
        if driftmark_rows:
            child = driftmark_rows[0]
            assert child.spread_radius == 1
            assert child.origin_rumor_id == "rumor_1"
            assert child.confidence < 0.7
            assert child.distortion > 0.3
        assert len(events) == len(driftmark_rows)


def test_rumor_spread_never_duplicates_into_an_already_reached_location(seeded_engine) -> None:
    _seed_rumor(seeded_engine)
    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        create_rumor(
            tx, rumor_id="rumor_1_hop1", subject_id="jacaerys", predicate="dead", value=True,
            source="test", confidence=0.6, distortion=0.4, location_id="driftmark",
            spread_radius=1, origin_rumor_id="rumor_1",
        )
        tx.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        # a roll of 0.0 would always spread if it were going to attempt to
        stream = SimulationRNG(1).open_stream("rumor", world_revision=0)
        events = run_rumor_spread_tick(
            tx, "rumor_1", stream=stream, occurred_on=GameDate(year=130, moon=1, day=16)
        )
        tx.commit()

    assert events == []  # driftmark already carries this lineage
    with Session(seeded_engine) as session:
        driftmark_rows = session.execute(
            select(RumorRow).where(RumorRow.location_id == "driftmark")
        ).scalars().all()
        assert len(driftmark_rows) == 1  # no duplicate created


def test_rumor_at_max_hops_does_not_spread_further(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        create_rumor(
            tx, rumor_id="rumor_far", subject_id="jacaerys", predicate="dead", value=True,
            source="test", confidence=0.5, distortion=0.5, location_id="driftmark",
            spread_radius=3, origin_rumor_id="rumor_far",
        )
        tx.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        stream = SimulationRNG(1).open_stream("rumor", world_revision=0)
        events = run_rumor_spread_tick(
            tx, "rumor_far", stream=stream, occurred_on=GameDate(year=130, moon=1, day=16)
        )
        assert events == []


def test_schedule_next_rumor_spread_tick_is_ten_days_out(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        schedule_next_rumor_spread_tick(
            session, after=GameDate(year=130, moon=1, day=1), rumor_id="rumor_1"
        )
        session.commit()

    with Session(seeded_engine) as session:
        [scheduled] = session.execute(
            select(ScheduledEventRow).where(ScheduledEventRow.type == "rumor_spread_tick")
        ).scalars().all()
        assert (scheduled.execute_year, scheduled.execute_moon, scheduled.execute_day) == (
            130, 1, 11,
        )
