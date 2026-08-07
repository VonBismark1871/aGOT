"""Pydantic schemas for hand-authored lore YAML
(docs/architecture.md §54-§57).

These validate `data/lore_src/**/*.yaml` at compile time; they are never
used at runtime. We store *facts*, not prose (§55) — no large text blocks,
just the structured data the simulation and the compiler's cross-reference
checks need. Parentage is the one place §56 asks for explicitly:
Fire & Blood is deliberately unreliable about who fathered Rhaenyra's
sons, so `Parentage` can carry a `disputed` status with candidate fathers
instead of forcing a single answer.
"""

from __future__ import annotations

from typing import Literal

import pydantic

LoreStatus = Literal["confirmed", "reported", "disputed", "unknown"]


class Parentage(pydantic.BaseModel):
    model_config = pydantic.ConfigDict(extra="forbid")

    father_id: str | None = None
    mother_id: str | None = None
    status: LoreStatus = "confirmed"
    disputed_candidates: tuple[str, ...] = ()
    """Other characters plausibly the true parent when `status` is
    "disputed" (docs/architecture.md §56's Harwin Strong example)."""


class CharacterLore(pydantic.BaseModel):
    model_config = pydantic.ConfigDict(extra="forbid")

    id: str
    name: str
    sex: Literal["male", "female"]
    house_id: str | None = None
    birth_year: int | None = None
    birth_moon: int | None = pydantic.Field(default=None, ge=1, le=12)
    birth_day: int | None = pydantic.Field(default=None, ge=1, le=30)
    parentage: Parentage | None = None
    traits: dict[str, float] = pydantic.Field(default_factory=dict)
    tags: tuple[str, ...] = ()
    source_refs: tuple[str, ...] = ()

    @pydantic.field_validator("traits")
    @classmethod
    def _traits_in_unit_interval(cls, traits: dict[str, float]) -> dict[str, float]:
        for key, value in traits.items():
            if not 0.0 <= value <= 1.0:
                raise ValueError(f"trait {key!r} must be between 0.0 and 1.0, got {value}")
        return traits


class HouseLore(pydantic.BaseModel):
    model_config = pydantic.ConfigDict(extra="forbid")

    id: str
    name: str
    seat_location_id: str | None = None
    liege_house_id: str | None = None
    region: str | None = None
    tags: tuple[str, ...] = ()
    source_refs: tuple[str, ...] = ()


class LocationLore(pydantic.BaseModel):
    model_config = pydantic.ConfigDict(extra="forbid")

    id: str
    name: str
    type: str
    region: str | None = None
    pos_x: float | None = None
    pos_y: float | None = None
    source_refs: tuple[str, ...] = ()


class DragonLore(pydantic.BaseModel):
    model_config = pydantic.ConfigDict(extra="forbid")

    id: str
    name: str
    rider_character_id: str | None = None
    hatch_year: int | None = None
    tags: tuple[str, ...] = ()
    source_refs: tuple[str, ...] = ()


class TitleLore(pydantic.BaseModel):
    model_config = pydantic.ConfigDict(extra="forbid")

    id: str
    name: str
    de_jure_liege_title_id: str | None = None
    territory_location_id: str | None = None
    initial_holder_character_id: str | None = None
    succession_law: str | None = None
    source_refs: tuple[str, ...] = ()


class RouteLore(pydantic.BaseModel):
    """A travel-graph edge (docs/architecture.md §25-§26). Geography, so
    it's lore, not campaign state — undirected: `travel_days` applies
    either direction until a scenario needs asymmetric routes (a river
    current, a one-way pass), which isn't the case for the vertical
    slice."""

    model_config = pydantic.ConfigDict(extra="forbid")

    id: str
    from_location_id: str
    to_location_id: str
    modes: tuple[str, ...]
    distance: float | None = None
    travel_days: dict[str, float]
    """mode -> days required by that mode. Every key in `modes` must have
    an entry here."""
    source_refs: tuple[str, ...] = ()

    @pydantic.model_validator(mode="after")
    def _travel_days_cover_every_mode(self) -> RouteLore:
        missing = set(self.modes) - set(self.travel_days)
        if missing:
            raise ValueError(f"travel_days is missing an entry for mode(s) {sorted(missing)}")
        for mode, days in self.travel_days.items():
            if days <= 0:
                raise ValueError(f"travel_days[{mode!r}] must be positive, got {days}")
        return self
