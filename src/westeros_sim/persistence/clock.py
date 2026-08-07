"""The concrete `WorldClock` adapter (docs/architecture.md §22).

Pure calendar arithmetic against `campaign.clock_year/moon/day` — this is
deliberately *not* where scheduled events get processed. That's
`simulation.scheduler`'s job, orchestrated by the `AdvanceTime` command
handler, so that "what date is it" stays a one-line question independent
of "what happened while time passed."
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from westeros_sim.domain.time import GameDate
from westeros_sim.persistence.models.campaign import CampaignRow


class SqlAlchemyWorldClock:
    def __init__(self, session: Session) -> None:
        self._session = session

    @property
    def _campaign(self) -> CampaignRow:
        return self._session.execute(select(CampaignRow)).scalar_one()

    @property
    def current_date(self) -> GameDate:
        campaign = self._campaign
        return GameDate(
            year=campaign.clock_year, moon=campaign.clock_moon, day=campaign.clock_day
        )

    def advance(self, days: int) -> GameDate:
        if days < 0:
            raise ValueError("cannot advance time by a negative number of days")
        campaign = self._campaign
        new_date = self.current_date.add_days(days)
        campaign.clock_year = new_date.year
        campaign.clock_moon = new_date.moon
        campaign.clock_day = new_date.day
        return new_date
