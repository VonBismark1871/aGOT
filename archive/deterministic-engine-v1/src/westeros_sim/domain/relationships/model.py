"""docs/architecture.md §11: relationships are directed (Corlys's feelings
toward Jace are tracked separately from Jace's toward Corlys) and
multidimensional — never a single "opinion" scalar.
"""

from __future__ import annotations

RELATIONSHIP_DIMENSIONS: tuple[str, ...] = (
    "affection",
    "trust",
    "respect",
    "fear",
    "obligation",
    "resentment",
)

MIN_VALUE = -100.0
MAX_VALUE = 100.0


def clamp(value: float) -> float:
    return max(MIN_VALUE, min(MAX_VALUE, value))
