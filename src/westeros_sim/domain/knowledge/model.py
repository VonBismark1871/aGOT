"""Claims and beliefs (docs/architecture.md §14-§16).

A `Claim` is world truth: an addressable, boolean proposition about a
character (§15's `claim_882: subject=viserys, predicate=alive,
value=true`). A `Belief` is what one specific character thinks a claim's
value is — which can, and in the flagship case does, disagree with the
claim's actual `value`. Nothing here decides *who gets to see* a claim's
true value versus a character's belief about it — that's
`application.services.knowledge` and, downstream, `mcp.queries`.
"""

from __future__ import annotations

import pydantic


class Claim(pydantic.BaseModel):
    model_config = pydantic.ConfigDict(frozen=True)

    id: str
    subject_id: str
    predicate: str
    value: bool
    description: str


class Belief(pydantic.BaseModel):
    model_config = pydantic.ConfigDict(frozen=True)

    character_id: str
    """Whose belief this is."""
    claim_id: str
    believed_value: bool
    confidence: float = pydantic.Field(ge=0.0, le=1.0)
    source: str
    """Where this belief came from, e.g. "battle_survivors",
    "captured_lysene_letter" (§15's own examples)."""
