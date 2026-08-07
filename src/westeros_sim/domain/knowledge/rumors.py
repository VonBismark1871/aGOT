"""Rumors (docs/architecture.md §16): a claim-shaped proposition that
travels, carrying its own `confidence` (like a `Belief`'s) and
`distortion` — how far a rumor's `value` may diverge from the truth. The
sponsor of a `spread_rumor` espionage mission (§38) picks whatever
`value` they want believed; nothing here decides truthfulness for them
(disinformation is exactly as mechanically valid as honest gossip).

Full communication-graph spreading (person → household → tavern →
merchant → ship → another settlement, §16's own list) is out of scope
for Spec 019's MVP — a rumor here spreads to everyone at one location
the instant it's created, not hop by hop over days. `spread_radius`
exists in the schema per §16 but only ever gets recorded at 0 for now —
a documented simplification, not the final system.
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
