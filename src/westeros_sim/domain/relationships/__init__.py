"""Directed, multidimensional relationships (docs/architecture.md §11,
Implementation Spec 009): pure value semantics only — clamping and the
fixed set of dimensions. The mutable, persisted side (`RelationshipRow`,
`RelationshipChangeRow`) and the rule that changes only happen alongside
a domain `Event` live in `application.services.relationships`.
"""

from westeros_sim.domain.relationships.model import (
    MAX_VALUE,
    MIN_VALUE,
    RELATIONSHIP_DIMENSIONS,
    clamp,
)

__all__ = ["MAX_VALUE", "MIN_VALUE", "RELATIONSHIP_DIMENSIONS", "clamp"]
