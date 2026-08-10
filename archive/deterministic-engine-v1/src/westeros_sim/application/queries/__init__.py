"""Queries: read-only lookups, never side-effecting.

See docs/architecture.md §39: player-facing queries are named
`query_known_*` and must filter by what the querying character actually
knows (Implementation Spec 011), never expose `WORLD TRUTH` directly.
Concrete queries are added starting with Implementation Spec 002.
"""

from westeros_sim.application.queries.base import Query, QueryHandler

__all__ = ["Query", "QueryHandler"]
