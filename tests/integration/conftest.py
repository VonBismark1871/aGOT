from __future__ import annotations

import datetime as dt

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from westeros_sim.domain.time import GameDate
from westeros_sim.persistence.engine import bootstrap_campaign, create_campaign_engine
from westeros_sim.persistence.models.characters import CharacterRow, CharacterStateRow
from westeros_sim.persistence.models.locations import LocationRow
from westeros_sim.persistence.models.routes import RouteRow


@pytest.fixture
def engine(tmp_path) -> Engine:
    engine = create_campaign_engine(tmp_path / "campaign.sqlite")
    bootstrap_campaign(
        engine,
        scenario_id="gullet_jace_survives",
        rng_seed=93847291,
        start_date=GameDate(year=130, moon=1, day=6),
    )
    return engine


@pytest.fixture
def seeded_engine(engine: Engine) -> Engine:
    """A campaign with two locations, a route between them, and one
    character already placed, for tests that need something to move
    along/reference."""
    with Session(engine) as session:
        session.add_all(
            [
                LocationRow(id="dragonstone", name="Dragonstone", type="castle"),
                LocationRow(id="driftmark", name="Driftmark", type="castle"),
                CharacterRow(
                    id="jacaerys",
                    name="Jacaerys Velaryon",
                    sex="male",
                    birth_year=114,
                    birth_moon=10,
                    birth_day=1,
                ),
            ]
        )
        session.flush()  # locations/characters must exist before character_state's FKs
        session.add(
            CharacterStateRow(
                character_id="jacaerys",
                alive=True,
                location_id="dragonstone",
                health=0.9,
                current_activity=None,
            )
        )
        session.add(
            RouteRow(
                id="dragonstone_driftmark",
                from_location_id="dragonstone",
                to_location_id="driftmark",
                modes=["ship", "dragon"],
                distance=37,
                travel_days={"ship": 1, "dragon": 0.2},
            )
        )
        session.commit()
    return engine


@pytest.fixture
def utcnow() -> dt.datetime:
    return dt.datetime.now(dt.UTC)
