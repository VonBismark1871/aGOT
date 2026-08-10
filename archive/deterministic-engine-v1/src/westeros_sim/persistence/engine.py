"""Engine creation and campaign bootstrap for `campaign.sqlite`
(docs/architecture.md §5, §65).

`create_campaign_engine` wires up WAL mode and foreign-key enforcement —
both are opt-in on SQLite and both matter here: WAL for the transactional
guarantees §5 relies on, foreign keys because they're one of the layers of
the invariant system (§69).

Schema creation here uses `Base.metadata.create_all`, which is what
`bootstrap_campaign` and the test suite use to stand up a fresh
`campaign.sqlite`. Upgrading an *existing* save when the schema changes is
what the Alembic migrations under `migrations/` are for.
"""

from __future__ import annotations

import datetime as dt
import sqlite3
import uuid
from pathlib import Path

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session

from westeros_sim import __version__
from westeros_sim.domain.time import GameDate
from westeros_sim.persistence.models.base import Base
from westeros_sim.persistence.models.campaign import CampaignRow

SCHEMA_VERSION = 1


def create_campaign_engine(path: str | Path, *, echo: bool = False) -> Engine:
    """Open (or create the file for) a `campaign.sqlite` engine."""
    engine = create_engine(f"sqlite:///{path}", echo=echo)
    event.listen(engine, "connect", _configure_sqlite_connection)
    return engine


def _configure_sqlite_connection(
    dbapi_connection: sqlite3.Connection, _connection_record: object
) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def bootstrap_campaign(
    engine: Engine,
    *,
    scenario_id: str,
    rng_seed: int,
    start_date: GameDate,
    campaign_id: str | None = None,
) -> str:
    """Create the schema and the single `campaign` header row for a brand
    new save. Returns the campaign id."""
    Base.metadata.create_all(engine)

    campaign_id = campaign_id or str(uuid.uuid4())
    with Session(engine) as session:
        session.add(
            CampaignRow(
                id=campaign_id,
                scenario_id=scenario_id,
                engine_version=__version__,
                schema_version=SCHEMA_VERSION,
                rng_seed=rng_seed,
                created_at=dt.datetime.now(dt.UTC),
                world_revision=0,
                clock_year=start_date.year,
                clock_moon=start_date.moon,
                clock_day=start_date.day,
            )
        )
        session.commit()
    return campaign_id
