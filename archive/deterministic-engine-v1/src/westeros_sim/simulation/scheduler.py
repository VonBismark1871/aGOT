"""The scheduler's queue operations (docs/architecture.md §23).

Thin wrapper over `ScheduledEventRow`: schedule something for a future
`GameDate`, and pop whatever's due on or before a given date. What a due
event actually *does* is the caller's problem — for Spec 006 that's
`AdvanceTime` completing travel activities; later specs (arrivals of
ravens, siege ticks, loan payments, dragon recovery checks — §23) reuse
the same queue.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from westeros_sim.domain.time import DAYS_PER_MOON, MOONS_PER_YEAR, GameDate
from westeros_sim.persistence.models.scheduled_events import ScheduledEventRow


def schedule_event(
    session: Session,
    *,
    id: str,  # noqa: A002 - matches ScheduledEventRow.id; clearest name here
    execute_at: GameDate,
    type: str,
    payload: dict[str, Any] | None = None,
    priority: int = 0,
) -> None:
    session.add(
        ScheduledEventRow(
            id=id,
            type=type,
            execute_year=execute_at.year,
            execute_moon=execute_at.moon,
            execute_day=execute_at.day,
            priority=priority,
            payload=payload or {},
            status="pending",
        )
    )


def pop_due_events(session: Session, on_date: GameDate) -> list[ScheduledEventRow]:
    """Mark every pending event due on or before `on_date` as fired, and
    return them ordered by (date, priority) — earliest and
    highest-priority first."""
    stmt = (
        select(ScheduledEventRow)
        .where(
            and_(
                ScheduledEventRow.status == "pending",
                _due_on_or_before(on_date),
            )
        )
        .order_by(
            ScheduledEventRow.execute_year,
            ScheduledEventRow.execute_moon,
            ScheduledEventRow.execute_day,
            ScheduledEventRow.priority.desc(),
        )
    )
    due = list(session.execute(stmt).scalars().all())
    for row in due:
        row.status = "fired"
    return due


def _due_on_or_before(on_date: GameDate):
    """A SQL predicate equivalent to `GameDate._ordinal() <= on_date's
    ordinal`, expressed over columns since we can't call the Python
    method from a `WHERE` clause."""
    ordinal = (on_date.year * MOONS_PER_YEAR + (on_date.moon - 1)) * DAYS_PER_MOON + (
        on_date.day - 1
    )
    row_ordinal = (
        ScheduledEventRow.execute_year * MOONS_PER_YEAR + (ScheduledEventRow.execute_moon - 1)
    ) * DAYS_PER_MOON + (ScheduledEventRow.execute_day - 1)
    return row_ordinal <= ordinal
