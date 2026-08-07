"""`SimulationRNG` — the only source of randomness anything in the engine
is allowed to use (docs/architecture.md §8, Implementation Spec 003).

Determinism here doesn't come from a persisted call counter; it comes from
deriving every roll straight from `(campaign_seed, stream, world_revision,
roll_index)`. `world_revision` already *is* the durable, replayable "what
state was the world in" identifier (§7), so a roll is reproducible from
data that's already committed to `campaign.sqlite` — no separate RNG
cursor to keep in sync or lose across a restart.

Claude never sees or supplies a roll (§8, CLAUDE.md rule 7): only a
`CommandHandler`, running inside `execute_command`, ever touches this
module.
"""

from __future__ import annotations

import hashlib
import random
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import TypeVar

T = TypeVar("T")


@dataclass(frozen=True)
class Roll:
    """A single recorded draw — enough to explain and reproduce it.

    Handlers that want a roll's provenance visible to the player (e.g. in
    an event's payload, per the §8 `random_roll`/`rng_stream` example) can
    just embed one of these.
    """

    stream: str
    world_revision: int
    index: int
    value: object


@dataclass
class RNGStream:
    """A named sequence of deterministic draws for one command's
    execution, scoped to the world_revision it was opened at."""

    campaign_seed: int
    name: str
    world_revision: int
    rolls: list[Roll] = field(default_factory=list)
    _next_index: int = field(default=0, repr=False)

    def randint(self, low: int, high: int) -> int:
        """A uniform integer in `[low, high]` inclusive."""
        value = self._random_for_next_draw().randint(low, high)
        self._record(value)
        return value

    def uniform(self, low: float, high: float) -> float:
        """A uniform float in `[low, high]`."""
        value = self._random_for_next_draw().uniform(low, high)
        self._record(value)
        return value

    def choice(self, options: Sequence[T]) -> T:
        """A uniform pick from a non-empty sequence."""
        if not options:
            raise ValueError("cannot choose from an empty sequence")
        value = self._random_for_next_draw().choice(options)
        self._record(value)
        return value

    def percent_roll(self) -> int:
        """A d100 roll (1-100), the common case for `persuasion_score`-style
        checks (docs/architecture.md §32)."""
        return self.randint(1, 100)

    def _random_for_next_draw(self) -> random.Random:
        seed = _derive_seed(self.campaign_seed, self.name, self.world_revision, self._next_index)
        return random.Random(seed)

    def _record(self, value: object) -> None:
        self.rolls.append(Roll(self.name, self.world_revision, self._next_index, value))
        self._next_index += 1


class SimulationRNG:
    """Opens deterministic `RNGStream`s for a campaign.

    Each stream is independent: drawing from `"diplomacy"` never affects
    what `"battle"` or `"espionage"` would produce, and drawing from the
    same stream name at two different `world_revision`s never collides.
    """

    def __init__(self, campaign_seed: int) -> None:
        self.campaign_seed = campaign_seed

    def open_stream(self, name: str, *, world_revision: int) -> RNGStream:
        return RNGStream(
            campaign_seed=self.campaign_seed, name=name, world_revision=world_revision
        )


def _derive_seed(campaign_seed: int, stream: str, world_revision: int, index: int) -> int:
    material = f"{campaign_seed}:{stream}:{world_revision}:{index}".encode()
    digest = hashlib.sha256(material).digest()
    return int.from_bytes(digest[:8], byteorder="big")
