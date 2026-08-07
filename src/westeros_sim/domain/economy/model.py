"""House economy (docs/architecture.md §33): treasury, monthly income,
monthly expenses. No per-source accounting yet (lands/ports/trade/taxes
income, army/fleet/court/repairs/mercenaries/debt expenses, §33) — those
are single aggregate numbers until something needs to break them apart
(likely Spec 016, once armies have a real upkeep cost).
"""

from __future__ import annotations

import pydantic


class Treasury(pydantic.BaseModel):
    model_config = pydantic.ConfigDict(frozen=True)

    house_id: str
    gold: float = pydantic.Field(ge=0.0)
    monthly_income: float = 0.0
    monthly_expenses: float = 0.0

    def can_afford(self, amount: float) -> bool:
        return amount <= self.gold

    def net_monthly(self) -> float:
        return self.monthly_income - self.monthly_expenses
