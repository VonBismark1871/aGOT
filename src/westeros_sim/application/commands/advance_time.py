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
`"monthly_upkeep"` events (Spec 015), `"army_arrival"` events (Spec
016), `"plot_tick"` events (Spec 018), `"mission_tick"` events (Spec
019), and `"siege_tick"` events (Spec 022), rescheduling the
self-sustaining ticks so the world keeps evolving whether or not the
player is watching (§86). An army's arrival, a plot's exposure or
resolution, a spy mission's exposure or success, and a siege breaking or
capturing its target all count as `until_interruption` stops, same as a
character's travel arrival — each is exactly as much "something the
player asked to see."
"""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from westeros_sim.application.commands.base import Command, CommandHandler, CommandResult
from westeros_sim.application.services.espionage import get_mission
from westeros_sim.application.services.intrigue import get_plot
from westeros_sim.application.services.military import complete_army_arrival
from westeros_sim.application.services.siege import get_siege
from westeros_sim.domain.errors import PreconditionError
from westeros_sim.domain.events import Event
from westeros_sim.domain.time import GameDate
from westeros_sim.persistence.clock import SqlAlchemyWorldClock
from westeros_sim.persistence.models.activities import ActivityRow
from westeros_sim.persistence.models.characters import CharacterStateRow
from westeros_sim.persistence.models.scheduled_events import ScheduledEventRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction
from westeros_sim.simulation.espionage import run_mission_tick, schedule_next_mission_tick
from westeros_sim.simulation.family import run_family_tick, schedule_next_family_tick
from westeros_sim.simulation.intrigue import run_plot_tick, schedule_next_plot_tick
from westeros_sim.simulation.rng import SimulationRNG
from westeros_sim.simulation.rumors import run_rumor_spread_tick
from westeros_sim.simulation.scheduler import pop_due_events
from westeros_sim.simulation.siege import run_siege_tick, schedule_next_siege_tick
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

        rng = SimulationRNG(tx.campaign_seed)
        intrigue_stream = rng.open_stream("intrigue", world_revision=tx.world_revision)
        espionage_stream = rng.open_stream("espionage", world_revision=tx.world_revision)
        diplomacy_stream = rng.open_stream("diplomacy", world_revision=tx.world_revision)
        family_stream = rng.open_stream("family", world_revision=tx.world_revision)
        rumor_stream = rng.open_stream("rumor", world_revision=tx.world_revision)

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
                    tick_events = run_strategic_tick(
                        tx, character_ids, diplomacy_stream=diplomacy_stream
                    )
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
                elif scheduled.type == "plot_tick":
                    plot_id = scheduled.payload["plot_id"]
                    plot_events = run_plot_tick(
                        tx,
                        plot_id,
                        exposure_roll=intrigue_stream.uniform(0.0, 1.0),
                        assassination_roll=intrigue_stream.uniform(0.0, 1.0),
                        occurred_on=current_date,
                    )
                    created_events.extend(plot_events)
                    if plot_events:
                        note = f"Something shifts around plot {plot_id}."
                        observations.append(note)
                        if until_interruption:
                            interruptions.append(note)
                    plot = get_plot(tx, plot_id)
                    if plot is not None and plot.status == "active":
                        schedule_next_plot_tick(session, after=current_date, plot_id=plot_id)
                elif scheduled.type == "mission_tick":
                    mission_id = scheduled.payload["mission_id"]
                    mission_events = run_mission_tick(
                        tx,
                        mission_id,
                        exposure_roll=espionage_stream.uniform(0.0, 1.0),
                        capture_roll=espionage_stream.uniform(0.0, 1.0),
                        occurred_on=current_date,
                    )
                    created_events.extend(mission_events)
                    if mission_events:
                        note = f"Something shifts around mission {mission_id}."
                        observations.append(note)
                        if until_interruption:
                            interruptions.append(note)
                    mission = get_mission(tx, mission_id)
                    if mission is not None and mission.status == "active":
                        schedule_next_mission_tick(
                            session, after=current_date, mission_id=mission_id
                        )
                elif scheduled.type == "siege_tick":
                    siege_id = scheduled.payload["siege_id"]
                    siege_events = run_siege_tick(tx, siege_id, occurred_on=current_date)
                    created_events.extend(siege_events)
                    if siege_events:
                        note = f"Something shifts around the siege of {siege_id}."
                        observations.append(note)
                        if until_interruption:
                            interruptions.append(note)
                    siege = get_siege(tx, siege_id)
                    if siege is not None and siege.status == "active":
                        schedule_next_siege_tick(session, after=current_date, siege_id=siege_id)
                elif scheduled.type == "family_tick":
                    marriage_id = scheduled.payload["marriage_id"]
                    family_events, still_married = run_family_tick(
                        tx, marriage_id, stream=family_stream, occurred_on=current_date
                    )
                    created_events.extend(family_events)
                    if family_events:
                        note = f"Something shifts around the family of {marriage_id}."
                        observations.append(note)
                        if until_interruption:
                            interruptions.append(note)
                    if still_married:
                        schedule_next_family_tick(
                            session, after=current_date, marriage_id=marriage_id
                        )
                elif scheduled.type == "rumor_spread_tick":
                    rumor_id = scheduled.payload["rumor_id"]
                    rumor_events = run_rumor_spread_tick(
                        tx, rumor_id, stream=rumor_stream, occurred_on=current_date
                    )
                    created_events.extend(rumor_events)
                    # a rumor spreading further is background color, not
                    # something worth interrupting the player for — same
                    # reasoning `strategic_tick`'s NPC micro-actions use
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
