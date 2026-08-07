"""Pydantic schemas for `data/scenarios/<id>/*.yaml`
(docs/architecture.md §3, §81, Implementation Spec 005).

A scenario is the one place the alternate history actually lives: it
overrides *starting* character state and title holders on top of
immutable lore, then hands off entirely to the simulation (§4 — nothing
here may encode what happens *after* the campaign starts).
"""

from __future__ import annotations

import pydantic

from westeros_sim.domain.time import GameDate


class ScenarioManifest(pydantic.BaseModel):
    model_config = pydantic.ConfigDict(extra="forbid")

    id: str
    name: str
    base_date: GameDate
    player_character_id: str
    rng_seed: int


class CharacterOverride(pydantic.BaseModel):
    model_config = pydantic.ConfigDict(extra="forbid")

    alive: bool = True
    location_id: str | None = None
    health: float = pydantic.Field(default=1.0, ge=0.0, le=1.0)
    current_activity: str | None = None


class ScenarioOverrides(pydantic.BaseModel):
    model_config = pydantic.ConfigDict(extra="forbid")

    characters: dict[str, CharacterOverride] = pydantic.Field(default_factory=dict)
    titles: dict[str, str | None] = pydantic.Field(default_factory=dict)
    """title_id -> holder_character_id, or `None` for an explicit vacancy.
    A title *absent* from this mapping keeps lore's default holder — see
    `scenarios.loader.load_scenario`."""


class ScenarioGoals(pydantic.BaseModel):
    """Reserved for Implementation Spec 010 (NPC goal system). Parsed and
    validated now so scenario authors can write the format; the loader
    does not yet apply it to any campaign table."""

    model_config = pydantic.ConfigDict(extra="forbid")

    goals: tuple[dict, ...] = ()
    """Shape is fixed once Implementation Spec 010 defines the Goal model."""


class ScenarioKnowledge(pydantic.BaseModel):
    """Reserved for Implementation Spec 011 (knowledge system) — this is
    where a scenario would encode a world-truth/belief gap like Viserys
    being alive and captive while the Blacks believe him dead (§14).
    Parsed and validated now; not yet applied to any campaign table."""

    model_config = pydantic.ConfigDict(extra="forbid")

    claims: tuple[dict, ...] = ()
