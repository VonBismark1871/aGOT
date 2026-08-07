"""Rumors (docs/architecture.md §16): a claim-shaped proposition that
travels, carrying its own `confidence` (like a `Belief`'s) and
`distortion` — how far a rumor's `value` may diverge from the truth. The
sponsor of a `spread_rumor` espionage mission (§38) picks whatever
`value` they want believed; nothing here decides truthfulness for them
(disinformation is exactly as mechanically valid as honest gossip).

A rumor is public at whatever location it's currently circulating in the
instant it exists there — that part was always true, Spec 019 and Spec
024 alike. What Spec 024 changes is how many locations that ends up
being: `domain.knowledge.rumor_spread` now carries a rumor hop by hop
across the travel graph over several ticks (`spread_radius` actually
means something now), instead of a single `RumorRow` at one location
forever. Full communication-graph spreading (household → tavern →
merchant → ship, §16's own finer-grained list) is still out of scope —
this hops location to location along `RouteGraph` edges, not through
individual people.
"""

from __future__ import annotations

import pydantic


class Rumor(pydantic.BaseModel):
    model_config = pydantic.ConfigDict(frozen=True)

    id: str
    subject_id: str
    predicate: str
    value: bool
    source: str
    confidence: float = pydantic.Field(ge=0.0, le=1.0)
    distortion: float = pydantic.Field(ge=0.0, le=1.0)
    spread_radius: int = pydantic.Field(default=0, ge=0)
