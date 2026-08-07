"""The `SpyMission` domain model (docs/architecture.md §38).

Only 5 of §38's 7 objectives get a real completion effect in Spec 019 —
`discover_army`, `discover_secret`, `observe_person`, `sabotage`,
`spread_rumor`. `intercept_letters` (no correspondence/letters system
exists) and `recruit_agent` (no persistent agent-network concept exists)
stay unmodeled, rejected at mission start rather than faked — the same
"document the gap" approach as `domain.diplomacy.model.OfferTerms`.
"""

from __future__ import annotations

import pydantic

SUPPORTED_OBJECTIVES: tuple[str, ...] = (
    "discover_army",
    "discover_secret",
    "observe_person",
    "sabotage",
    "spread_rumor",
)

ALL_OBJECTIVES: tuple[str, ...] = (
    *SUPPORTED_OBJECTIVES,
    "intercept_letters",
    "recruit_agent",
)


class SpyMission(pydantic.BaseModel):
    model_config = pydantic.ConfigDict(frozen=True)

    id: str
    sponsor_id: str
    agent_id: str
    target_id: str
    """What the mission is about — a character_id, army_id, or secret_id
    depending on `objective`; interpreted by `application.services.
    espionage`, not by this model."""
    objective: str
    progress: float = pydantic.Field(ge=0.0, le=1.0)
    secrecy: float = pydantic.Field(ge=0.0, le=1.0)
    risk: float = pydantic.Field(ge=0.0, le=1.0)
    """The agent's own chance of being captured, checked only if the
    mission is exposed — distinct from `secrecy`, which governs whether
    exposure happens at all."""
    status: str = "active"
    """`"active"`, `"exposed"`, or `"succeeded"`. Unlike a `Plot`, a spy
    mission has no separate "completed but might still fail" final
    roll (§38 doesn't describe one) — reaching full progress without
    exposure *is* success."""
