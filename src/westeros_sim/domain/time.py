"""The in-world calendar (docs/architecture.md §22).

The simulation's base unit of time is the day, expressed as a
(year, moon, day) triple rather than a real-world date — Westeros keeps its
own calendar. `WorldClock` is the interface `persistence` implements in
Implementation Spec 002; the scheduler (`simulation/scheduler.py`) and
`advance_time`/`advance_until`/`advance_until_interruption` behaviour land
in Implementation Spec 006.
"""

from __future__ import annotations

from functools import total_ordering
from typing import Protocol, runtime_checkable

import pydantic

DAYS_PER_MOON = 30
MOONS_PER_YEAR = 12


@total_ordering
class GameDate(pydantic.BaseModel):
    """An immutable point on the in-world calendar."""

    model_config = pydantic.ConfigDict(frozen=True)

    year: int
    moon: int = pydantic.Field(ge=1, le=MOONS_PER_YEAR)
    day: int = pydantic.Field(ge=1, le=DAYS_PER_MOON)

    def _ordinal(self) -> int:
        return (self.year * MOONS_PER_YEAR + (self.moon - 1)) * DAYS_PER_MOON + (
            self.day - 1
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, GameDate):
            return NotImplemented
        return self._ordinal() == other._ordinal()

    def __lt__(self, other: object) -> bool:
        if not isinstance(other, GameDate):
            return NotImplemented
        return self._ordinal() < other._ordinal()

    def __hash__(self) -> int:
        return hash(self._ordinal())

    def add_days(self, days: int) -> GameDate:
        """Return the date `days` days after this one. Pure arithmetic —
        does not touch the campaign clock; use `WorldClock.advance` for
        that, which also produces the scheduler side effects in Spec 006.
        """
        ordinal = self._ordinal() + days
        if ordinal < 0:
            raise ValueError("GameDate cannot go before year 0, moon 1, day 1")
        day = ordinal % DAYS_PER_MOON + 1
        total_moons = ordinal // DAYS_PER_MOON
        moon = total_moons % MOONS_PER_YEAR + 1
        year = total_moons // MOONS_PER_YEAR
        return GameDate(year=year, moon=moon, day=day)

    def days_until(self, other: GameDate) -> int:
        """How many days from this date until `other` — negative if
        `other` is earlier."""
        return other._ordinal() - self._ordinal()


@runtime_checkable
class WorldClock(Protocol):
    """Read/advance the current campaign date.

    Implemented by the persistence layer against `campaign.world_clock`
    (docs/architecture.md §5, §22). This skeleton defines the contract
    only; `advance` here means "move the clock forward and return the new
    date" — interruption handling and the scheduler are Spec 006.
    """

    @property
    def current_date(self) -> GameDate: ...

    def advance(self, days: int) -> GameDate: ...
