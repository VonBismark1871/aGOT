"""The monthly upkeep tick (docs/architecture.md §33, Implementation
Spec 015): the other half of "income + expenses" actually doing
something, alongside the solvency check `application.services.economy`
enforces on spending. Every `MONTHLY_UPKEEP_INTERVAL_DAYS` (30), each
named house's `net_monthly()` (income minus expenses) is applied to its
treasury — deposited if positive, spent (up to what's actually there) if
negative. A house running a deficit it can't fully cover isn't an error;
it just can't spend money it doesn't have, same as any other transaction.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from westeros_sim.application.services.economy import deposit, get_treasury, spend
from westeros_sim.domain.economy.model import Treasury
from westeros_sim.domain.events import Event
from westeros_sim.domain.time import GameDate
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction
from westeros_sim.simulation.scheduler import schedule_event

MONTHLY_UPKEEP_INTERVAL_DAYS = 30


def schedule_next_monthly_upkeep(session, *, after: GameDate, house_ids: Sequence[str]) -> None:
    schedule_event(
        session,
        id=f"upkeep_{uuid.uuid4().hex}",
        execute_at=after.add_days(MONTHLY_UPKEEP_INTERVAL_DAYS),
        type="monthly_upkeep",
        payload={"house_ids": list(house_ids)},
    )


def run_monthly_upkeep(
    tx: SqlAlchemyWorldTransaction, house_ids: Sequence[str], *, occurred_on: GameDate
) -> list[Event]:
    events: list[Event] = []
    for house_id in house_ids:
        treasury = get_treasury(tx, house_id)
        if treasury is None:
            continue
        net = Treasury(
            house_id=treasury.house_id,
            gold=treasury.gold,
            monthly_income=treasury.monthly_income,
            monthly_expenses=treasury.monthly_expenses,
        ).net_monthly()
        if net == 0:
            continue

        event = Event(
            id=f"evt_{uuid.uuid4().hex}",
            type="monthly_upkeep",
            occurred_on=occurred_on,
            payload={
                "house_id": house_id,
                "monthly_income": treasury.monthly_income,
                "monthly_expenses": treasury.monthly_expenses,
            },
        )
        if net > 0:
            deposit(tx, house_id=house_id, amount=net, reason="monthly income", source_event=event)
        else:
            shortfall = min(-net, treasury.gold)
            if shortfall > 0:
                spend(
                    tx,
                    house_id=house_id,
                    amount=shortfall,
                    reason="monthly expenses",
                    source_event=event,
                )
        events.append(event)

    return events
