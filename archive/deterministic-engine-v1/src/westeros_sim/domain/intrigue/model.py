"""The `Plot` domain model (docs/architecture.md §37).

The player never calls `kill_character(...)` directly — they call
`start_assassination_plot(...)`, and a `Plot` appears: `participants`,
`secrecy`, `progress`, `exposure_risk`, `resources`. "Убийство является
возможным финалом цепочки" (§37) — assassination is a *possible* ending,
not a guaranteed one: a plot can be exposed before it completes, and even
a completed plot's final attempt can fail (see `resolution.py`).

Only `type: "assassination"` exists for Spec 018 — other plot types
(§89's broader Intrigue phase might eventually want a coup, a frame-up,
...) wait on whatever would actually consume them.
"""

from __future__ import annotations

import pydantic

PLOT_TYPES: tuple[str, ...] = ("assassination",)


class Plot(pydantic.BaseModel):
    model_config = pydantic.ConfigDict(frozen=True)

    id: str
    type: str
    sponsor_id: str
    target_id: str
    participant_ids: tuple[str, ...]
    secrecy: float = pydantic.Field(ge=0.0, le=1.0)
    progress: float = pydantic.Field(ge=0.0, le=1.0)
    resources: float = pydantic.Field(ge=0.0)
    status: str = "active"
    """`"active"`, `"exposed"`, `"succeeded"`, or `"failed"`."""


BASE_SECRECY = 0.85
SECRECY_LOSS_PER_PARTICIPANT = 0.08
MIN_SECRECY = 0.1


def initial_secrecy(participant_count: int) -> float:
    """More conspirators, harder to keep quiet (§37's `secrecy` starts
    high for a lone sponsor and erodes with every extra participant)."""
    return max(MIN_SECRECY, BASE_SECRECY - SECRECY_LOSS_PER_PARTICIPANT * participant_count)
