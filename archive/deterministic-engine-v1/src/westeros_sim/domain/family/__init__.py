"""Marriage's mechanical consequences: heirs and title succession
(docs/architecture.md §31, §28-29, Implementation Spec 024).
"""

from westeros_sim.domain.family.heirs import (
    CONCEPTION_CHANCE_PER_TICK,
    pick_given_name,
    resolve_child_sex,
    resolve_conception,
    surname_for_house,
)
from westeros_sim.domain.family.succession import HeirCandidate, resolve_heir

__all__ = [
    "CONCEPTION_CHANCE_PER_TICK",
    "HeirCandidate",
    "pick_given_name",
    "resolve_child_sex",
    "resolve_conception",
    "resolve_heir",
    "surname_for_house",
]
