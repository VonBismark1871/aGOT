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


class HouseOverride(pydantic.BaseModel):
    """A house's starting treasury (docs/architecture.md §33,
    Implementation Spec 015). A house *absent* from `overrides.houses`
    still gets a treasury row, at 0/0/0 — see `scenarios.loader`."""

    model_config = pydantic.ConfigDict(extra="forbid")

    gold: float = pydantic.Field(default=0.0, ge=0.0)
    monthly_income: float = 0.0
    monthly_expenses: float = 0.0


class DragonOverride(pydantic.BaseModel):
    """A dragon's starting mutable state (docs/architecture.md §36,
    Implementation Spec 016). A lore dragon *absent* here still gets a
    `dragon_state` row if it has a living, located rider — docked
    wherever its rider starts — same as a character absent from
    `overrides.characters` staying pure lore, not yet part of the
    simulation; see `scenarios.loader`."""

    model_config = pydantic.ConfigDict(extra="forbid")

    alive: bool = True
    location_id: str | None = None
    health: float = pydantic.Field(default=1.0, ge=0.0, le=1.0)
    bond: float = pydantic.Field(default=1.0, ge=0.0, le=1.0)
    experience: float = pydantic.Field(default=0.0, ge=0.0, le=1.0)
    combat_power: float = pydantic.Field(default=10.0, ge=0.0)


class ArmySeed(pydantic.BaseModel):
    """A starting `Army` (docs/architecture.md §34, Implementation Spec
    016) — full morale/supplies/cohesion, no fatigue, garrisoned (no
    `destination_id`) until a `move_army` command sends it somewhere."""

    model_config = pydantic.ConfigDict(extra="forbid")

    id: str
    owner_house_id: str
    commander_character_id: str | None = None
    location_id: str
    levies: int = pydantic.Field(default=0, ge=0)
    men_at_arms: int = pydantic.Field(default=0, ge=0)
    knights: int = pydantic.Field(default=0, ge=0)
    archers: int = pydantic.Field(default=0, ge=0)
    cavalry: int = pydantic.Field(default=0, ge=0)
    mercenaries: int = pydantic.Field(default=0, ge=0)


class ScenarioArmies(pydantic.BaseModel):
    """docs/architecture.md §34, Implementation Spec 016."""

    model_config = pydantic.ConfigDict(extra="forbid")

    armies: tuple[ArmySeed, ...] = ()


class ScenarioOverrides(pydantic.BaseModel):
    model_config = pydantic.ConfigDict(extra="forbid")

    characters: dict[str, CharacterOverride] = pydantic.Field(default_factory=dict)
    titles: dict[str, str | None] = pydantic.Field(default_factory=dict)
    """title_id -> holder_character_id, or `None` for an explicit vacancy.
    A title *absent* from this mapping keeps lore's default holder — see
    `scenarios.loader.load_scenario`."""
    houses: dict[str, HouseOverride] = pydantic.Field(default_factory=dict)
    dragons: dict[str, DragonOverride] = pydantic.Field(default_factory=dict)


class GoalSeed(pydantic.BaseModel):
    """A starting `Goal` (docs/architecture.md §12) for one in-play
    character. `type: "be_at"` with `target_id` set to a location is the
    only goal type the strategic tick (Spec 014) currently knows how to
    act on — see `simulation.ticks`."""

    model_config = pydantic.ConfigDict(extra="forbid")

    id: str
    character_id: str
    type: str
    target_id: str | None = None
    priority: float = pydantic.Field(ge=0.0, le=1.0)
    utility: float = pydantic.Field(ge=0.0, le=1.0)


class ScenarioGoals(pydantic.BaseModel):
    """docs/architecture.md §12, Implementation Spec 010/014."""

    model_config = pydantic.ConfigDict(extra="forbid")

    goals: tuple[GoalSeed, ...] = ()


class ClaimSeed(pydantic.BaseModel):
    """A world-truth proposition a scenario asserts from the start —
    e.g. §14's "Viserys is alive [and captive]", regardless of who
    believes it."""

    model_config = pydantic.ConfigDict(extra="forbid")

    id: str
    subject_id: str
    predicate: str
    value: bool
    description: str


class BeliefSeed(pydantic.BaseModel):
    """One character's starting opinion about a `ClaimSeed`, which may
    disagree with its `value` — the whole point of §14."""

    model_config = pydantic.ConfigDict(extra="forbid")

    character_id: str
    claim_id: str
    believed_value: bool
    confidence: float = pydantic.Field(ge=0.0, le=1.0)
    source: str


class ScenarioKnowledge(pydantic.BaseModel):
    """docs/architecture.md §14-16, Implementation Spec 011. This is
    where a scenario encodes a world-truth/belief gap like Viserys being
    alive and captive while the Blacks believe him dead."""

    model_config = pydantic.ConfigDict(extra="forbid")

    claims: tuple[ClaimSeed, ...] = ()
    beliefs: tuple[BeliefSeed, ...] = ()


class SecretSeed(pydantic.BaseModel):
    """A starting `Secret` (docs/architecture.md §19, Implementation
    Spec 019) — structurally like a `ClaimSeed`, but nobody starts
    knowing it; only a succeeded `discover_secret` espionage mission
    grants `SecretKnowledge` of it."""

    model_config = pydantic.ConfigDict(extra="forbid")

    id: str
    subject_id: str
    predicate: str
    value: bool
    description: str


class ScenarioSecrets(pydantic.BaseModel):
    """docs/architecture.md §19, Implementation Spec 019."""

    model_config = pydantic.ConfigDict(extra="forbid")

    secrets: tuple[SecretSeed, ...] = ()
