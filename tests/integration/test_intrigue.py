"""Implementation Spec 018: starting an assassination plot, and the tick
that advances it — §37's own framing: the player never calls
kill_character directly, and even a completed plot's final attempt can
fail."""

from __future__ import annotations

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from westeros_sim.application.commands.advance_time import AdvanceTimeHandler
from westeros_sim.application.commands.base import Command, execute_command
from westeros_sim.application.commands.intrigue import StartAssassinationPlotHandler
from westeros_sim.application.services.intrigue import (
    get_plot,
    list_participants,
    start_assassination_plot,
)
from westeros_sim.domain.errors import PreconditionError
from westeros_sim.domain.time import GameDate
from westeros_sim.persistence.models.characters import CharacterRow, CharacterStateRow
from westeros_sim.persistence.models.houses import HouseTreasuryRow
from westeros_sim.persistence.models.intrigue import PlotRow
from westeros_sim.persistence.models.scheduled_events import ScheduledEventRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction
from westeros_sim.simulation.intrigue import run_plot_tick


def _add_corlys(engine, *, house_id: str | None = None) -> None:
    with Session(engine) as session:
        session.add(
            CharacterRow(
                id="corlys", name="Corlys Velaryon", sex="male", birth_year=53,
                house_id=house_id,
            )
        )
        session.flush()
        session.add(
            CharacterStateRow(
                character_id="corlys", alive=True, location_id="dragonstone", health=0.6
            )
        )
        session.commit()


def test_start_assassination_plot_creates_the_plot_and_participants(seeded_engine) -> None:
    _add_corlys(seeded_engine)
    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        event = start_assassination_plot(
            tx, plot_id="plot_1", sponsor_id="jacaerys", target_id="corlys",
            participant_ids=(), resources=0.0,
        )
        tx.append_event(event)
        tx.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        plot = get_plot(tx, "plot_1")
        assert plot is not None
        assert plot.sponsor_id == "jacaerys"
        assert plot.target_id == "corlys"
        assert plot.status == "active"
        assert plot.progress == 0.0
        assert list_participants(tx, "plot_1") == []


def test_cannot_plot_against_yourself(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        with pytest.raises(PreconditionError, match="themselves"):
            start_assassination_plot(
                tx, plot_id="plot_1", sponsor_id="jacaerys", target_id="jacaerys",
                participant_ids=(), resources=0.0,
            )


def test_cannot_plot_against_a_dead_target(seeded_engine) -> None:
    _add_corlys(seeded_engine)
    with Session(seeded_engine) as session:
        state = session.get(CharacterStateRow, "corlys")
        state.alive = False
        state.location_id = None
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        with pytest.raises(PreconditionError, match="not alive"):
            start_assassination_plot(
                tx, plot_id="plot_1", sponsor_id="jacaerys", target_id="corlys",
                participant_ids=(), resources=0.0,
            )


def test_resources_are_checked_for_solvency_before_the_plot_is_created(seeded_engine) -> None:
    _add_corlys(seeded_engine)
    with Session(seeded_engine) as session:
        char = session.get(CharacterRow, "jacaerys")
        char.house_id = "house_targaryen"
        session.add(HouseTreasuryRow(house_id="house_targaryen", gold=10.0))
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        with pytest.raises(PreconditionError, match="cannot afford"):
            start_assassination_plot(
                tx, plot_id="plot_1", sponsor_id="jacaerys", target_id="corlys",
                participant_ids=(), resources=1000.0,
            )


def test_resources_are_actually_spent_from_the_sponsors_treasury(seeded_engine) -> None:
    _add_corlys(seeded_engine)
    with Session(seeded_engine) as session:
        char = session.get(CharacterRow, "jacaerys")
        char.house_id = "house_targaryen"
        session.add(HouseTreasuryRow(house_id="house_targaryen", gold=100.0))
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        event = start_assassination_plot(
            tx, plot_id="plot_1", sponsor_id="jacaerys", target_id="corlys",
            participant_ids=(), resources=40.0,
        )
        tx.append_event(event)
        tx.commit()

    with Session(seeded_engine) as session:
        treasury = session.get(HouseTreasuryRow, "house_targaryen")
        assert treasury.gold == 60.0


def test_more_participants_means_less_initial_secrecy(seeded_engine) -> None:
    _add_corlys(seeded_engine)
    with Session(seeded_engine) as session:
        session.add(
            CharacterRow(id="mysaria", name="Mysaria", sex="female", birth_year=100)
        )
        session.flush()
        session.add(
            CharacterStateRow(
                character_id="mysaria", alive=True, location_id="dragonstone", health=0.8
            )
        )
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        event = start_assassination_plot(
            tx, plot_id="plot_solo", sponsor_id="jacaerys", target_id="corlys",
            participant_ids=(), resources=0.0,
        )
        tx.append_event(event)
        event2 = start_assassination_plot(
            tx, plot_id="plot_group", sponsor_id="jacaerys", target_id="corlys",
            participant_ids=("mysaria",), resources=0.0,
        )
        tx.append_event(event2)
        tx.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        solo = get_plot(tx, "plot_solo")
        group = get_plot(tx, "plot_group")
        assert solo.secrecy > group.secrecy


def test_run_plot_tick_exposes_the_plot_on_a_low_roll(seeded_engine) -> None:
    _add_corlys(seeded_engine)
    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        event = start_assassination_plot(
            tx, plot_id="plot_1", sponsor_id="jacaerys", target_id="corlys",
            participant_ids=(), resources=0.0,
        )
        tx.append_event(event)
        tx.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        events = run_plot_tick(
            tx, "plot_1", exposure_roll=0.0, assassination_roll=1.0,
            occurred_on=GameDate(year=130, moon=1, day=11),
        )
        tx.commit()
        assert [e.type for e in events] == ["plot_exposed"]

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        plot = get_plot(tx, "plot_1")
        assert plot.status == "exposed"
        state = session.get(CharacterStateRow, "corlys")
        assert state.alive is True  # exposure alone doesn't hurt the target


def test_run_plot_tick_advances_progress_without_completing(seeded_engine) -> None:
    _add_corlys(seeded_engine)
    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        event = start_assassination_plot(
            tx, plot_id="plot_1", sponsor_id="jacaerys", target_id="corlys",
            participant_ids=(), resources=0.0,
        )
        tx.append_event(event)
        tx.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        events = run_plot_tick(
            tx, "plot_1", exposure_roll=1.0, assassination_roll=1.0,
            occurred_on=GameDate(year=130, moon=1, day=11),
        )
        tx.commit()
        assert events == []

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        plot = get_plot(tx, "plot_1")
        assert plot.status == "active"
        assert 0.0 < plot.progress < 1.0


def test_a_completed_plot_can_still_fail_its_final_attempt(seeded_engine) -> None:
    _add_corlys(seeded_engine)
    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        event = start_assassination_plot(
            tx, plot_id="plot_1", sponsor_id="jacaerys", target_id="corlys",
            participant_ids=(), resources=0.0,
        )
        tx.append_event(event)
        tx.commit()

    with Session(seeded_engine) as session:
        row = session.get(PlotRow, "plot_1")
        row.progress = 0.9
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        events = run_plot_tick(
            tx, "plot_1", exposure_roll=1.0, assassination_roll=0.99,
            occurred_on=GameDate(year=130, moon=1, day=11),
        )
        tx.commit()
        assert [e.type for e in events] == ["assassination_attempt_failed"]

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        plot = get_plot(tx, "plot_1")
        assert plot.status == "failed"
        state = session.get(CharacterStateRow, "corlys")
        assert state.alive is True


def test_a_completed_plot_can_succeed_and_kill_the_target(seeded_engine) -> None:
    _add_corlys(seeded_engine)
    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        event = start_assassination_plot(
            tx, plot_id="plot_1", sponsor_id="jacaerys", target_id="corlys",
            participant_ids=(), resources=0.0,
        )
        tx.append_event(event)
        tx.commit()

    with Session(seeded_engine) as session:
        row = session.get(PlotRow, "plot_1")
        row.progress = 0.9
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        events = run_plot_tick(
            tx, "plot_1", exposure_roll=1.0, assassination_roll=0.0,
            occurred_on=GameDate(year=130, moon=1, day=11),
        )
        tx.commit()
        assert [e.type for e in events] == ["death"]

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        plot = get_plot(tx, "plot_1")
        assert plot.status == "succeeded"
        state = session.get(CharacterStateRow, "corlys")
        assert state.alive is False
        assert state.location_id is None


def test_start_assassination_plot_command_schedules_the_first_tick(seeded_engine) -> None:
    _add_corlys(seeded_engine)
    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        command = Command(
            command_id="cmd_plot", type="start_assassination_plot", actor_id="jacaerys",
            idempotency_key="idem_plot",
            payload={"plot_id": "plot_1", "target_id": "corlys"},
        )
        result = execute_command(command, StartAssassinationPlotHandler(), tx)
        assert result.status == "success"

    with Session(seeded_engine) as session:
        [scheduled] = session.execute(
            select(ScheduledEventRow).where(ScheduledEventRow.type == "plot_tick")
        ).scalars().all()
        assert scheduled.payload == {"plot_id": "plot_1"}


def test_advance_time_eventually_resolves_an_active_plot(seeded_engine) -> None:
    """Whatever the RNG does, an active plot can't tick forever — every
    tick either exposes it or advances progress toward a completion that
    itself resolves success/failure. 60 days is enough ticks (every 5
    days) to guarantee it's no longer active."""
    _add_corlys(seeded_engine)
    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        command = Command(
            command_id="cmd_plot", type="start_assassination_plot", actor_id="jacaerys",
            idempotency_key="idem_plot",
            payload={"plot_id": "plot_1", "target_id": "corlys"},
        )
        execute_command(command, StartAssassinationPlotHandler(), tx)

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
        plot = get_plot(tx, "plot_1")
        assert plot.status != "active"
