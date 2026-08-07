"""Progressing an active plot by one tick (docs/architecture.md §37,
Implementation Spec 018) — the assassination-plot analogue of
`simulation.ticks`'s strategic tick and `simulation.upkeep`'s monthly
upkeep, reused by `advance_time` the same way. Unlike those two, a plot
tick doesn't reschedule itself unconditionally — `advance_time` only
calls `schedule_next_plot_tick` again if the plot is still `"active"`
after `run_plot_tick` (a resolved plot has nothing left to tick).

A succeeded assassination is also the first (and so far only) place
`application.services.succession.resolve_succession_on_death` fires
(Implementation Spec 024) — any title the target held is checked for an
automatic heir the moment they die, exactly like a real death would
trigger it.
"""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from westeros_sim.application.services.characters import kill_character
from westeros_sim.application.services.succession import resolve_succession_on_death
from westeros_sim.domain.events import Event
from westeros_sim.domain.intrigue.advance import advance_plot
from westeros_sim.domain.intrigue.resolution import resolve_assassination_attempt
from westeros_sim.domain.time import GameDate
from westeros_sim.persistence.models.intrigue import PlotRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction
from westeros_sim.simulation.scheduler import schedule_event

PLOT_TICK_INTERVAL_DAYS = 5
TARGET_BASE_DEFENSE = 0.3
"""No bodyguard/fortification system exists yet (§37 doesn't specify
one) — every target gets this flat baseline until one does."""


def schedule_next_plot_tick(session: Session, *, after: GameDate, plot_id: str) -> None:
    schedule_event(
        session,
        id=f"plottick_{uuid.uuid4().hex}",
        execute_at=after.add_days(PLOT_TICK_INTERVAL_DAYS),
        type="plot_tick",
        payload={"plot_id": plot_id},
    )


def run_plot_tick(
    tx: SqlAlchemyWorldTransaction,
    plot_id: str,
    *,
    exposure_roll: float,
    assassination_roll: float,
    occurred_on: GameDate,
) -> list[Event]:
    """Returns every event created. Caller is responsible for appending
    them and for calling `schedule_next_plot_tick` again if the plot's
    `status` is still `"active"` afterward."""
    session = tx.session
    plot = session.get(PlotRow, plot_id)
    if plot is None or plot.status != "active":  # pragma: no cover - defensive
        return []

    result = advance_plot(secrecy=plot.secrecy, progress=plot.progress, random_roll=exposure_roll)
    plot.progress = result.new_progress

    if result.exposed:
        plot.status = "exposed"
        return [
            Event(
                id=f"evt_{uuid.uuid4().hex}",
                type="plot_exposed",
                occurred_on=occurred_on,
                actor_ids=(plot.sponsor_id, plot.target_id),
                payload={"plot_id": plot_id},
            )
        ]

    if not result.completed:
        return []

    succeeded = resolve_assassination_attempt(
        target_defense=TARGET_BASE_DEFENSE, random_roll=assassination_roll
    )
    if succeeded:
        plot.status = "succeeded"
        kill_event = Event(
            id=f"evt_{uuid.uuid4().hex}",
            type="death",
            occurred_on=occurred_on,
            actor_ids=(plot.sponsor_id, plot.target_id),
            payload={"plot_id": plot_id, "cause": "assassination"},
        )
        kill_character(
            tx, character_id=plot.target_id, reason="assassinated", source_event=kill_event
        )
        succession_events = resolve_succession_on_death(
            tx, deceased_id=plot.target_id, occurred_on=occurred_on
        )
        return [kill_event, *succession_events]

    plot.status = "failed"
    return [
        Event(
            id=f"evt_{uuid.uuid4().hex}",
            type="assassination_attempt_failed",
            occurred_on=occurred_on,
            actor_ids=(plot.sponsor_id, plot.target_id),
            payload={"plot_id": plot_id},
        )
    ]
