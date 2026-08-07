"""The `travel` command (docs/architecture.md §26, §40, Implementation
Spec 006).

Starts a travel `Activity` and schedules its arrival — it does not move
the actor immediately. Arrival happens when `advance_time` processes the
scheduled `"travel_arrival"` event, same as any other command whose
effects unfold over multiple days (§78's `speak_to` example, generalized
to travel).
"""

from __future__ import annotations

import math
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from westeros_sim.application.commands.base import Command, CommandHandler, CommandResult
from westeros_sim.domain.errors import PreconditionError
from westeros_sim.domain.events import Event
from westeros_sim.domain.movement.routes import RouteEdge, RouteGraph
from westeros_sim.persistence.clock import SqlAlchemyWorldClock
from westeros_sim.persistence.models.activities import ActivityRow
from westeros_sim.persistence.models.characters import CharacterStateRow
from westeros_sim.persistence.models.locations import LocationRow
from westeros_sim.persistence.models.routes import RouteRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction
from westeros_sim.simulation.scheduler import schedule_event


class TravelHandler(CommandHandler[Command]):
    """`payload`: `{"destination_id": str, "mode": str | None}`."""

    def handle(self, command: Command, tx: SqlAlchemyWorldTransaction) -> CommandResult:
        session = tx.session
        destination_id = command.payload["destination_id"]
        requested_mode = command.payload.get("mode")

        state = session.get(CharacterStateRow, command.actor_id)
        if state is None or not state.alive:
            raise PreconditionError(f"{command.actor_id} cannot travel: not alive or unknown")
        if state.current_activity is not None:
            raise PreconditionError(
                f"{command.actor_id} is already engaged in activity {state.current_activity!r}"
            )
        if state.location_id is None:
            raise PreconditionError(f"{command.actor_id} has no current location")
        if session.get(LocationRow, destination_id) is None:
            raise PreconditionError(f"unknown destination {destination_id!r}")
        if state.location_id == destination_id:
            raise PreconditionError(f"{command.actor_id} is already at {destination_id!r}")

        graph = _load_route_graph(session)
        plan = graph.shortest_path(state.location_id, destination_id, mode=requested_mode)
        if plan is None:
            raise PreconditionError(
                f"no route from {state.location_id!r} to {destination_id!r}"
                + (f" by {requested_mode!r}" if requested_mode else "")
            )

        clock = SqlAlchemyWorldClock(session)
        start_date = clock.current_date
        duration_days = max(1, math.ceil(plan.total_days))
        expected_end_date = start_date.add_days(duration_days)
        mode_used = plan.modes_used[0] if plan.modes_used else requested_mode

        activity_id = f"act_{uuid.uuid4().hex}"
        session.add(
            ActivityRow(
                id=activity_id,
                type="travel",
                actor_id=command.actor_id,
                origin_location_id=state.location_id,
                destination_location_id=destination_id,
                mode=mode_used,
                start_year=start_date.year,
                start_moon=start_date.moon,
                start_day=start_date.day,
                expected_end_year=expected_end_date.year,
                expected_end_moon=expected_end_date.moon,
                expected_end_day=expected_end_date.day,
                status="active",
            )
        )
        state.current_activity = activity_id

        schedule_event(
            session,
            id=f"sched_{uuid.uuid4().hex}",
            execute_at=expected_end_date,
            type="travel_arrival",
            payload={"activity_id": activity_id},
        )

        tx.append_event(
            Event(
                id=f"evt_{uuid.uuid4().hex}",
                type="travel_departed",
                occurred_on=start_date,
                actor_ids=(command.actor_id,),
                location_id=state.location_id,
                payload={
                    "destination_id": destination_id,
                    "mode": mode_used,
                    "expected_arrival": expected_end_date.model_dump(),
                },
            )
        )

        return CommandResult(
            status="success",
            observations=(
                f"{command.actor_id} sets out for {destination_id}, "
                f"expected to arrive in {duration_days} day(s).",
            ),
        )


def _load_route_graph(session: Session) -> RouteGraph:
    rows = session.execute(select(RouteRow)).scalars().all()
    return RouteGraph(
        RouteEdge(
            row.id, row.from_location_id, row.to_location_id, tuple(row.modes), row.travel_days
        )
        for row in rows
    )
