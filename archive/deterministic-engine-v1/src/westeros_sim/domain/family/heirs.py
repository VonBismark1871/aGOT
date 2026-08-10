"""Conceiving a child for a married couple (docs/architecture.md §31,
Implementation Spec 024) — marriage's first mechanical consequence
beyond the bare record `application.services.marriages.create_marriage`
already writes.

No fertility/age modeling (§9 never asked for that level of individual
attribute depth) — every eligible marriage gets the same flat per-tick
chance, the same "no per-agent skill differentiates this yet"
simplification `RUMOR_BASE_CONFIDENCE`/`BASE_SECRECY` already use
elsewhere in this codebase.
"""

from __future__ import annotations

CONCEPTION_CHANCE_PER_TICK = 0.2

MALE_GIVEN_NAMES: tuple[str, ...] = (
    "Aemon", "Aegon", "Baelon", "Daeron", "Jon", "Robert", "Willem", "Denys",
)
FEMALE_GIVEN_NAMES: tuple[str, ...] = (
    "Rhaena", "Elaena", "Alysanne", "Jeyne", "Catelyn", "Alys", "Maera", "Shaera",
)
"""A small, deliberately generic pool — not real per-house/per-culture
naming conventions, which this codebase has no data for. Flavor drawn
from a fixed table by `SimulationRNG`, same as everything else here —
never invented by Claude (CLAUDE.md rule 4)."""


def resolve_conception(*, random_roll: float) -> bool:
    """`random_roll` is drawn from `SimulationRNG`'s `"family"` stream by
    the caller (§8), once per family tick a marriage is still active for."""
    return random_roll < CONCEPTION_CHANCE_PER_TICK


def resolve_child_sex(*, random_roll: float) -> str:
    return "male" if random_roll < 0.5 else "female"


def pick_given_name(*, sex: str, random_roll: float) -> str:
    pool = MALE_GIVEN_NAMES if sex == "male" else FEMALE_GIVEN_NAMES
    index = min(int(random_roll * len(pool)), len(pool) - 1)
    return pool[index]


def surname_for_house(house_id: str | None) -> str | None:
    """`"house_targaryen"` -> `"Targaryen"`; `None` for a child with no
    house tie at all (both parents houseless)."""
    if house_id is None:
        return None
    return house_id.removeprefix("house_").replace("_", " ").title()
