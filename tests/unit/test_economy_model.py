import pydantic
import pytest

from westeros_sim.domain.economy import Treasury


def test_can_afford() -> None:
    treasury = Treasury(house_id="house_velaryon", gold=100.0)
    assert treasury.can_afford(100.0) is True
    assert treasury.can_afford(100.01) is False
    assert treasury.can_afford(0.0) is True


def test_net_monthly() -> None:
    treasury = Treasury(
        house_id="house_velaryon", gold=0.0, monthly_income=50.0, monthly_expenses=30.0
    )
    assert treasury.net_monthly() == 20.0


def test_negative_gold_is_rejected() -> None:
    with pytest.raises(pydantic.ValidationError):
        Treasury(house_id="house_velaryon", gold=-1.0)
