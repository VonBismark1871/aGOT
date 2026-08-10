"""The `Memory` model (docs/architecture.md §17).

A memory is not a copy of the event it's about — §17's own example: Corlys
remembers Jace's refusal as "he humiliated me publicly" (salience 0.91,
valence -0.74), while Baela remembers the *same event* as "he resisted
political pressure" (valence +0.34). `interpretation` is that subjective
gloss; `event_id` is the only tie back to what actually, objectively
happened.
"""

from __future__ import annotations

import pydantic


class Memory(pydantic.BaseModel):
    model_config = pydantic.ConfigDict(frozen=True)

    id: str
    character_id: str
    """Whose memory this is."""
    event_id: str
    interpretation: str
    salience: float = pydantic.Field(ge=0.0, le=1.0)
    """How significant this feels to them, independent of how "big" the
    event objectively was."""
    valence: float = pydantic.Field(ge=-1.0, le=1.0)
    """Emotional charge: negative (upsetting) to positive (pleasing)."""
    confidence: float = pydantic.Field(ge=0.0, le=1.0)
    """How sure they are their interpretation is accurate — memory is
    fallible even about facts the character directly witnessed."""
