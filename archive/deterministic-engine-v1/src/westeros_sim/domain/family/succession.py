"""Automatic title succession on a holder's death (docs/architecture.md
§28-29, Implementation Spec 024).

Only `"male-preference_cognatic_primogeniture"` is computable here —
`"conquest"` and `"designated_heir"` leave the title vacant on death,
the same deliberately-vacant shape `prince_of_dragonstone`'s own seed
already has (§74: its vacancy *is* the scenario's opening political
question). Neither of those two succession laws has an algorithmic
answer for "who's next" the way primogeniture does — a conqueror or a
named successor can't be invented, only recorded once one exists.
"""

from __future__ import annotations

import dataclasses

from westeros_sim.domain.time import GameDate

MALE_PREFERENCE_COGNATIC_PRIMOGENITURE = "male-preference_cognatic_primogeniture"


@dataclasses.dataclass(frozen=True)
class HeirCandidate:
    character_id: str
    sex: str
    birth_date: GameDate


def resolve_heir(*, succession_law: str | None, candidates: list[HeirCandidate]) -> str | None:
    """The eldest candidate, with a living male candidate taking
    precedence over an elder female one — §31's "male-preference"
    reading of cognatic primogeniture. `None` if the law isn't
    computable or there are no living candidates at all."""
    if succession_law != MALE_PREFERENCE_COGNATIC_PRIMOGENITURE or not candidates:
        return None
    males = [c for c in candidates if c.sex == "male"]
    pool = males if males else candidates
    return min(pool, key=lambda c: c.birth_date).character_id
