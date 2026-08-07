import pydantic
import pytest
from hypothesis import given
from hypothesis import strategies as st

from westeros_sim.domain.time import GameDate


def test_ordering() -> None:
    early = GameDate(year=130, moon=1, day=5)
    late = GameDate(year=130, moon=1, day=6)
    assert early < late
    assert late > early
    assert early <= early
    assert early == GameDate(year=130, moon=1, day=5)


def test_add_days_rolls_over_moon_and_year() -> None:
    start = GameDate(year=130, moon=1, day=29)
    assert start.add_days(1) == GameDate(year=130, moon=1, day=30)
    assert start.add_days(2) == GameDate(year=130, moon=2, day=1)
    assert start.add_days(2 + 30 * 11) == GameDate(year=131, moon=1, day=1)


def test_add_days_zero_is_identity() -> None:
    date = GameDate(year=130, moon=1, day=6)
    assert date.add_days(0) == date


def test_rejects_out_of_range_moon_and_day() -> None:
    with pytest.raises(pydantic.ValidationError):
        GameDate(year=130, moon=13, day=1)
    with pytest.raises(pydantic.ValidationError):
        GameDate(year=130, moon=1, day=31)


def test_is_frozen() -> None:
    date = GameDate(year=130, moon=1, day=6)
    with pytest.raises(pydantic.ValidationError):
        date.day = 7  # type: ignore[misc]


@given(st.integers(min_value=0, max_value=100), st.integers(min_value=0, max_value=2000))
def test_add_days_is_monotonic(days: int, extra_days: int) -> None:
    start = GameDate(year=130, moon=1, day=6)
    first = start.add_days(days)
    second = first.add_days(extra_days)
    assert second >= first
    assert second == start.add_days(days + extra_days)
