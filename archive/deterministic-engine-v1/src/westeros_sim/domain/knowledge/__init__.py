"""Claims, knowledge, and beliefs (docs/architecture.md §14-§16,
Implementation Spec 011).

See CLAUDE.md rule 8: there is no `query_world_truth` reachable by the
game-master agent. `application.services.knowledge` reads/writes both
world truth (`ClaimRow`) and beliefs (`BeliefRow`); `mcp.queries` uses it
to filter what a query tool returns, never exposing a raw truth lookup.
"""

from westeros_sim.domain.knowledge.model import Belief, Claim

__all__ = ["Belief", "Claim"]
