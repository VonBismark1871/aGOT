"""The append-only event envelope (docs/architecture.md §6, §20-§21).

`Event` is the generic ledger record every command handler appends to a
`WorldTransaction`. Concrete event *types* (`birth`, `travel`,
`diplomatic_agreement`, ...) and their payload schemas belong to the
bounded context that produces them and are introduced starting with
Implementation Spec 002 — this module only fixes the shared envelope shape
so every part of the engine agrees on it.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import pydantic

from westeros_sim.domain.time import GameDate


class Event(pydantic.BaseModel):
    """Something that happened in the world, recorded once and never
    mutated afterwards."""

    model_config = pydantic.ConfigDict(frozen=True)

    id: str
    type: str
    occurred_on: GameDate
    actor_ids: tuple[str, ...] = ()
    location_id: str | None = None
    payload: Mapping[str, Any] = pydantic.Field(default_factory=dict)
