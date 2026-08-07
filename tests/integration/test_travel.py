"""Implementation Spec 006's flagship behavior: `travel` starts an
activity with a real duration; `advance_time` is what actually moves the
character, on the right day, via the scheduler — not the travel command
itself.
"""

from __future__ import annotations

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from westeros_sim.application.commands.advance_time import AdvanceTimeHandler
from westeros_sim.application.commands.base import Command, execute_command
from westeros_sim.application.commands.travel import TravelHandler
from westeros_sim.domain.errors import PreconditionError
from westeros_sim.persistence.models.activities import ActivityRow
from westeros_sim.persistence.models.characters import CharacterStateRow
from westeros_sim.persistence.models.events import EventRow
from westeros_sim.persistence.models.scheduled_events import ScheduledEventRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction


def _travel(destination_id: str, mode: str | None = None, **overrides) -> Command:
    payload = {
        "command_id": "cmd_travel",
        "type": "travel",
        "actor_id": "jacaerys",
        "idempotency_key": "idem_travel",
        "payload": {"destination_id": destination_id, "mode": mode},
    }
    payload.update(overrides)
    return Command(**payload)


def _advance(**payload_overrides) -> Command:
    return Command(
        command_id="cmd_advance",
        type="advance_time",
        actor_id="jacaerys",
        idempotency_key="idem_advance",
        payload=payload_overrides,
    )


def test_travel_starts_an_active_activity_without_moving_immediately(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result = execute_command(_travel("driftmark", mode="ship"), TravelHandler(), tx)
        assert result.status == "success"

    with Session(seeded_engine) as session:
        state = session.get(CharacterStateRow, "jacaerys")
        # still at dragonstone — travel takes a day, advance_time hasn't run yet
        assert state.location_id == "dragonstone"
        assert state.current_activity is not None

        activity = session.get(ActivityRow, state.current_activity)
        assert activity.status == "active"
        assert activity.destination_location_id == "driftmark"
        assert activity.mode == "ship"

        scheduled = session.execute(select(ScheduledEventRow)).scalars().all()
        assert len(scheduled) == 1
        assert scheduled[0].type == "travel_arrival"

        events = session.execute(select(EventRow)).scalars().all()
        assert [e.type for e in events] == ["travel_departed"]


def test_advance_time_by_days_completes_travel_on_arrival_day(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        execute_command(_travel("driftmark", mode="ship"), TravelHandler(), tx)  # 1 day by ship

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result = execute_command(_advance(days=1), AdvanceTimeHandler(), tx)
        assert result.status == "success"
        assert result.elapsed_days == 1
        assert len(result.created_events) == 1
        assert result.created_events[0].type == "travel_arrived"

    with Session(seeded_engine) as session:
        state = session.get(CharacterStateRow, "jacaerys")
        assert state.location_id == "driftmark"
        assert state.current_activity is None

        activities = session.execute(select(ActivityRow)).scalars().all()
        assert activities[0].status == "completed"

        events = session.execute(select(EventRow)).scalars().all()
        assert {e.type for e in events} == {"travel_departed", "travel_arrived"}


def test_advance_time_stops_early_on_interruption(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        # dragon mode: ceil(0.2) = 1 day, same duration as ship here, so
        # use ship (1.0 day) vs a longer window to prove the early stop
        execute_command(_travel("driftmark", mode="ship"), TravelHandler(), tx)

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result = execute_command(_advance(until_interruption=True), AdvanceTimeHandler(), tx)
        assert result.status == "success"
        assert result.elapsed_days == 1  # stopped the day arrival fired, not further
        assert len(result.interruptions) == 1

    with Session(seeded_engine) as session:
        state = session.get(CharacterStateRow, "jacaerys")
        assert state.location_id == "driftmark"


def test_advance_time_until_a_specific_date(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result = execute_command(
            _advance(until={"year": 130, "moon": 1, "day": 10}), AdvanceTimeHandler(), tx
        )
        assert result.elapsed_days == 4  # from day 6 to day 10


def test_travel_rejects_unknown_destination(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        with pytest.raises(PreconditionError):
            execute_command(_travel("nowhere"), TravelHandler(), tx)


def test_travel_rejects_when_already_traveling(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        execute_command(_travel("driftmark"), TravelHandler(), tx)

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        with pytest.raises(PreconditionError, match="already engaged"):
            execute_command(
                _travel("driftmark", command_id="cmd_travel_2", idempotency_key="idem_travel_2"),
                TravelHandler(),
                tx,
            )


def test_travel_rejects_same_destination_as_current_location(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        with pytest.raises(PreconditionError, match="already at"):
            execute_command(_travel("dragonstone"), TravelHandler(), tx)


def test_travel_rejects_unreachable_mode(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        with pytest.raises(PreconditionError, match="no route"):
            execute_command(_travel("driftmark", mode="horse"), TravelHandler(), tx)
