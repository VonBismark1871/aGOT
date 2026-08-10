"""Treasury reads/writes (docs/architecture.md §33, Implementation
Spec 015). `spend`/`deposit`/`transfer` are the only ways
`house_treasuries.gold` changes, and — matching the pattern every other
service here follows — always tied to the `Event` that justifies it.
`spend` (and therefore `transfer`) raises if the house can't afford it:
"Все обещания денег проверяют платежеспособность" (§15's own line) is
enforced here, not left to callers to remember.
"""

from __future__ import annotations

from westeros_sim.domain.errors import PreconditionError
from westeros_sim.domain.events import Event
from westeros_sim.persistence.models.houses import HouseTreasuryRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction


def get_treasury(tx: SqlAlchemyWorldTransaction, house_id: str) -> HouseTreasuryRow | None:
    return tx.session.get(HouseTreasuryRow, house_id)


def check_solvency(tx: SqlAlchemyWorldTransaction, house_id: str, amount: float) -> bool:
    treasury = get_treasury(tx, house_id)
    return treasury is not None and treasury.gold >= amount


def spend(
    tx: SqlAlchemyWorldTransaction,
    *,
    house_id: str,
    amount: float,
    reason: str,
    source_event: Event,
) -> HouseTreasuryRow:
    if amount < 0:
        raise ValueError("amount must be non-negative")
    treasury = get_treasury(tx, house_id)
    if treasury is None:
        raise PreconditionError(f"{house_id!r} has no treasury")
    if treasury.gold < amount:
        raise PreconditionError(
            f"{house_id!r} cannot afford {amount:g} gold ({reason}); "
            f"treasury holds {treasury.gold:g}"
        )
    treasury.gold -= amount
    return treasury


def deposit(
    tx: SqlAlchemyWorldTransaction,
    *,
    house_id: str,
    amount: float,
    reason: str,
    source_event: Event,
) -> HouseTreasuryRow:
    if amount < 0:
        raise ValueError("amount must be non-negative")
    treasury = get_treasury(tx, house_id)
    if treasury is None:
        raise PreconditionError(f"{house_id!r} has no treasury")
    treasury.gold += amount
    return treasury


def transfer(
    tx: SqlAlchemyWorldTransaction,
    *,
    from_house_id: str,
    to_house_id: str,
    amount: float,
    reason: str,
    source_event: Event,
) -> None:
    spend(tx, house_id=from_house_id, amount=amount, reason=reason, source_event=source_event)
    deposit(tx, house_id=to_house_id, amount=amount, reason=reason, source_event=source_event)
