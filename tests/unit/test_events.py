import pydantic
import pytest

from westeros_sim.domain.events import Event
from westeros_sim.domain.time import GameDate


def test_event_defaults() -> None:
    event = Event(
        id="evt_1",
        type="travel",
        occurred_on=GameDate(year=130, moon=1, day=6),
    )
    assert event.actor_ids == ()
    assert event.location_id is None
    assert event.payload == {}


def test_event_carries_actors_and_payload() -> None:
    event = Event(
        id="evt_1921",
        type="diplomatic_agreement",
        occurred_on=GameDate(year=130, moon=1, day=11),
        actor_ids=("jacaerys", "corlys"),
        location_id="dragonstone",
        payload={"agreement": "velaryon_support"},
    )
    assert event.actor_ids == ("jacaerys", "corlys")
    assert event.payload["agreement"] == "velaryon_support"


def test_event_is_frozen() -> None:
    event = Event(
        id="evt_1",
        type="travel",
        occurred_on=GameDate(year=130, moon=1, day=6),
    )
    with pytest.raises(pydantic.ValidationError):
        event.type = "battle"  # type: ignore[misc]
