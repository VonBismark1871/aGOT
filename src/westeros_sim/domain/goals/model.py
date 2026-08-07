"""The `Goal` model (docs/architecture.md §12).

Pure domain data — `priority` (how much this character cares, relative to
their other goals) and `utility` (how valuable pursuing it looks *right
now*, which can shift with world state) are deliberately separate fields,
matching §12's own list; conflating them into one "importance" scalar
would lose exactly the distinction the candidate-action evaluator
(`evaluator.py`) needs.
"""

from __future__ import annotations

from typing import Literal

import pydantic

from westeros_sim.domain.time import GameDate

GoalStatus = Literal["active", "completed", "abandoned", "failed"]
GoalVisibility = Literal["public", "hidden"]


class Goal(pydantic.BaseModel):
    model_config = pydantic.ConfigDict(frozen=True)

    id: str
    character_id: str
    """Whose goal this is."""
    type: str
    target_id: str | None = None
    """Another character, house, title, or location, depending on `type`."""
    priority: float = pydantic.Field(ge=0.0, le=1.0)
    utility: float = pydantic.Field(ge=0.0, le=1.0)
    progress: float = pydantic.Field(default=0.0, ge=0.0, le=1.0)
    deadline: GameDate | None = None
    visibility: GoalVisibility = "public"
    status: GoalStatus = "active"
