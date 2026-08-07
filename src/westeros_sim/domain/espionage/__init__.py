"""Spy missions (docs/architecture.md §38, Implementation Spec 019).
"Информация становится gameplay resource" — a completed mission's
payload is real information (an army's composition, a secret's truth,
where a character actually is), not a flat stat bonus.
"""

from westeros_sim.domain.espionage.advance import (
    MissionAdvanceResult,
    advance_mission,
    exposure_chance,
)
from westeros_sim.domain.espionage.model import ALL_OBJECTIVES, SUPPORTED_OBJECTIVES, SpyMission

__all__ = [
    "ALL_OBJECTIVES",
    "SUPPORTED_OBJECTIVES",
    "MissionAdvanceResult",
    "SpyMission",
    "advance_mission",
    "exposure_chance",
]
