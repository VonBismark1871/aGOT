"""The `advance_time` command (docs/architecture.md §22, §40,
Implementation Spec 006).

Three modes in one command, selected by `payload`:

- `{"days": N}` — advance exactly N days.
- `{"until": {"year": Y, "moon": M, "day": D}}` — advance up to that date.
- `{"until_interruption": true}` — advance until *something* fires (a
  travel arrival, later a raven, a siege tick, ...), capped at
  `MAX_INTERRUPTION_LOOKAHEAD_DAYS` so a quiet world doesn't loop forever.

Time advances one day at a time so a scheduled event due partway through
a multi-day request still fires on the right day, not all at once at the
end.

Also processes `"strategic_tick"` events (Implementation Spec 014),
`"monthly_upkeep"` events (Spec 015), and `"army_arrival"` events (Spec
016), rescheduling the self-sustaining ticks so the world keeps evolving
whether or not the player is watching (§86). An army's arrival *does*
count as an `until_interruption` stop, same as a character's — it's
exactly as much "something the player asked to see" as their own travel
arrival.
"""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from westeros_sim.application.commands.base import Command, CommandHandler, CommandResult
from westeros_sim.application.services.military import complete_army_arrival
from westeros_sim.domain.errors import PreconditionError
from westeros_sim.domain.events import Event
from westeros_sim.domain.time import GameDate
from westeros_sim.persistence.clock import SqlAlchemyWorldClock
from westeros_sim.persistence.models.activities import ActivityRow
from westeros_sim.persistence.models.characters import CharacterStateRow
from westeros_sim.persistence.models.scheduled_events import ScheduledEventRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction
from westeros_sim.simulation.scheduler import pop_due_events
from westeros_sim.simulation.ticks import run_strategic_tick, schedule_next_strategic_tick
from westeros_sim.simulation.upkeep import run_monthly_upkeep, schedule_next_monthly_upkeep

MAX_INTERRUPTION_LOOKAHEAD_DAYS = 3650


class AdvanceTimeHandler(CommandHandler[Command]):
    def handle(self, command: Command, tx: SqlAlchemyWorldTransaction) -> CommandResult:
        session = tx.session
        clock = SqlAlchemyWorldClock(session)
        start_date = clock.current_date

        until_interruption = bool(command.payload.get("until_interruption"))
        if "days" in command.payload:
            total_days = int(command.payload["days"])
            if total_days < 0:
                raise PreconditionError("advance_time days must be non-negative")
        elif "until" in command.payload:
            target = GameDate.model_validate(command.payload["until"])
            total_days = start_date.days_until(target)
            if total_days < 0:
                raise PreconditionError("advance_time until-date is in the past")
        elif until_interruption:
            total_days = MAX_INTERRUPTION_LOOKAHEAD_DAYS
        else:
            raise PreconditionError(
                "advance_time requires one of: days, until, until_interruption"
            )

        created_events: list[Event] = []
        interruptions: list[str] = []
        observations: list[str] = []
        elapsed_days = 0

        for _ in range(total_days):
            current_date = clock.advance(1)
            elapsed_days += 1
            due = pop_due_events(session, current_date)

            for scheduled in due:
                if scheduled.type == "travel_arrival":
                    event, note = _complete_travel_arrival(session, scheduled, current_date)
                    created_events.append(event)
                    observations.append(note)
                    if until_interruption:
                        interruptions.append(note)
                elif scheduled.type == "strategic_tick":
                    character_ids = scheduled.payload["character_ids"]
                    tick_events = run_strategic_tick(tx, character_ids)
                    created_events.extend(tick_events)
                    # the world keeps moving whether or not the player is
                    # watching (§86) — a tick reschedules itself
                    schedule_next_strategic_tick(
                        session, after=current_date, character_ids=character_ids
                    )
                elif scheduled.type == "monthly_upkeep":
                    house_ids = scheduled.payload["house_ids"]
                    upkeep_events = run_monthly_upkeep(
                        tx, house_ids, occurred_on=current_date
                    )
                    created_events.extend(upkeep_events)
                    schedule_next_monthly_upkeep(
                        session, after=current_date, house_ids=house_ids
                    )
                elif scheduled.type == "army_arrival":
                    event = complete_army_arrival(
                        tx,
                        army_id=scheduled.payload["army_id"],
                        duration_days=scheduled.payload["duration_days"],
                        arrival_date=current_date,
                    )
                    created_events.append(event)
                    note = f"{scheduled.payload['army_id']} arrives at {event.location_id}."
                    observations.append(note)
                    if until_interruption:
                        interruptions.append(note)
                else:  # pragma: no cover - no other scheduled event types exist yet
                    raise PreconditionError(f"unknown scheduled event type {scheduled.type!r}")

            if until_interruption and due:
                break

        for event in created_events:
            tx.append_event(event)

        return CommandResult(
            status="success",
            elapsed_days=elapsed_days,
            observations=tuple(observations),
            created_events=tuple(created_events),
            interruptions=tuple(interruptions),
        )


def _complete_travel_arrival(
    session: Session, scheduled: ScheduledEventRow, arrival_date: GameDate
) -> tuple[Event, str]:
    activity_id = scheduled.payload["activity_id"]
    activity = session.get(ActivityRow, activity_id)
    if activity is None or activity.status != "active":  # pragma: no cover - defensive
        raise PreconditionError(
            f"travel_arrival fired for unknown/inactive activity {activity_id!r}"
        )

    state = session.get(CharacterStateRow, activity.actor_id)
    state.location_id = activity.destination_location_id
    state.current_activity = None
    activity.status = "completed"

    event = Event(
        id=f"evt_{uuid.uuid4().hex}",
        type="travel_arrived",
        occurred_on=arrival_date,
        actor_ids=(activity.actor_id,),
        location_id=activity.destination_location_id,
        payload={"activity_id": activity_id, "origin_id": activity.origin_location_id},
    )
    note = f"{activity.actor_id} arrives at {activity.destination_location_id}."
    return event, note
