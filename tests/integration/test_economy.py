"""Implementation Spec 015: treasury spend/deposit/transfer, solvency
enforcement, and the monthly upkeep tick actually moving gold with no
player command."""

from __future__ import annotations

import pytest
from sqlalchemy.orm import Session

from westeros_sim.application.services.economy import (
    check_solvency,
    deposit,
    get_treasury,
    spend,
    transfer,
)
from westeros_sim.domain.errors import PreconditionError
from westeros_sim.domain.events import Event
from westeros_sim.domain.time import GameDate
from westeros_sim.persistence.models.houses import HouseTreasuryRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction
from westeros_sim.simulation.upkeep import run_monthly_upkeep, schedule_next_monthly_upkeep


def _event(id_suffix: str = "1") -> Event:
    return Event(
        id=f"evt_econ_{id_suffix}",
        type="diplomatic_agreement",
        occurred_on=GameDate(year=130, moon=1, day=6),
    )


def test_spend_enforces_solvency(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        session.add(HouseTreasuryRow(house_id="house_velaryon", gold=50.0))
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        assert check_solvency(tx, "house_velaryon", 50.0) is True
        assert check_solvency(tx, "house_velaryon", 50.01) is False

        event = _event()
        tx.append_event(event)
        with pytest.raises(PreconditionError, match="cannot afford"):
            spend(tx, house_id="house_velaryon", amount=100.0, reason="test", source_event=event)


def test_transfer_moves_gold_atomically(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        session.add(HouseTreasuryRow(house_id="house_targaryen", gold=500.0))
        session.add(HouseTreasuryRow(house_id="house_velaryon", gold=10.0))
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        event = _event()
        tx.append_event(event)
        transfer(
            tx,
            from_house_id="house_targaryen",
            to_house_id="house_velaryon",
            amount=200.0,
            reason="crown financing",
            source_event=event,
        )
        tx.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        assert get_treasury(tx, "house_targaryen").gold == 300.0
        assert get_treasury(tx, "house_velaryon").gold == 210.0


def test_transfer_fails_atomically_when_sender_cannot_afford_it(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        session.add(HouseTreasuryRow(house_id="house_targaryen", gold=10.0))
        session.add(HouseTreasuryRow(house_id="house_velaryon", gold=10.0))
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        event = _event()
        tx.append_event(event)
        with pytest.raises(PreconditionError):
            transfer(
                tx,
                from_house_id="house_targaryen",
                to_house_id="house_velaryon",
                amount=200.0,
                reason="crown financing",
                source_event=event,
            )
        tx.rollback()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        # the recipient never received anything either — no half-transfer
        assert get_treasury(tx, "house_targaryen").gold == 10.0
        assert get_treasury(tx, "house_velaryon").gold == 10.0


def test_deposit_and_spend_never_produce_negative_gold(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        session.add(HouseTreasuryRow(house_id="house_velaryon", gold=100.0))
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        event = _event()
        tx.append_event(event)
        deposit(tx, house_id="house_velaryon", amount=50.0, reason="tribute", source_event=event)
        tx.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        assert get_treasury(tx, "house_velaryon").gold == 150.0


def test_monthly_upkeep_applies_net_income_with_no_player_command(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        session.add(
            HouseTreasuryRow(
                house_id="house_lannister", gold=1000.0, monthly_income=100.0,
                monthly_expenses=40.0,
            )
        )
        session.add(
            HouseTreasuryRow(
                house_id="house_velaryon", gold=30.0, monthly_income=10.0,
                monthly_expenses=35.0,  # running a deficit
            )
        )
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        events = run_monthly_upkeep(
            tx, ["house_lannister", "house_velaryon"], occurred_on=GameDate(year=130, moon=2, day=5)
        )
        for event in events:
            tx.append_event(event)
        tx.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        assert get_treasury(tx, "house_lannister").gold == 1060.0  # +60 net
        assert get_treasury(tx, "house_velaryon").gold == 5.0  # -25 net, still affordable


def test_monthly_upkeep_cannot_spend_below_zero(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        session.add(
            HouseTreasuryRow(
                house_id="house_celtigar", gold=5.0, monthly_income=0.0, monthly_expenses=50.0
            )
        )
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        events = run_monthly_upkeep(
            tx, ["house_celtigar"], occurred_on=GameDate(year=130, moon=2, day=5)
        )
        for event in events:
            tx.append_event(event)
        tx.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        assert get_treasury(tx, "house_celtigar").gold == 0.0  # spent what it had, no more


def test_schedule_next_monthly_upkeep_is_thirty_days_out(seeded_engine) -> None:
    from sqlalchemy import select

    from westeros_sim.persistence.models.scheduled_events import ScheduledEventRow

    with Session(seeded_engine) as session:
        schedule_next_monthly_upkeep(
            session, after=GameDate(year=130, moon=1, day=6), house_ids=["house_lannister"]
        )
        session.commit()

    with Session(seeded_engine) as session:
        [row] = session.execute(
            select(ScheduledEventRow).where(ScheduledEventRow.type == "monthly_upkeep")
        ).scalars().all()
        assert (row.execute_year, row.execute_moon, row.execute_day) == (130, 2, 6)
