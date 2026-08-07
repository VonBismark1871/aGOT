"""Secrets (docs/architecture.md §19): a proposition that stays hidden
by default, structurally separate from `Claim`/`Belief` — "Secret должен
существовать отдельно от knowledge" (§19's own words). The distinction
that matters isn't the shape (it's nearly identical to `Claim`/`Belief`)
but the access rule: Claude never gets a list of every `Secret` — only
the engine does; a character can only ever be asked about one *specific*
`secret_id` they already hold `SecretKnowledge` of, never enumerate what
secrets exist (see `mcp.queries.query_known_secret`).
"""

from __future__ import annotations

import pydantic


class Secret(pydantic.BaseModel):
    model_config = pydantic.ConfigDict(frozen=True)

    id: str
    subject_id: str
    predicate: str
    value: bool
    description: str


class SecretKnowledge(pydantic.BaseModel):
    model_config = pydantic.ConfigDict(frozen=True)

    secret_id: str
    character_id: str
    confidence: float = pydantic.Field(ge=0.0, le=1.0)
    source: str
    """Where this knowledge came from, e.g. "espionage:mission_42"."""
