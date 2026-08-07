"""Internal services `CommandHandler`s call, as opposed to `Command`s
Claude can invoke directly (docs/architecture.md §41's distinction between
AI-facing tools and domain functions).

`relationships.apply_relationship_change` is the concrete example CLAUDE.md
rule 3 has in mind: there is no `change_relationship` MCP tool, and there
never will be — only this function, called from inside a handler, tied to
the `Event` that justifies the change. `knowledge` is CLAUDE.md rule 8's:
there is no `query_world_truth` MCP tool either. `memory.form_memory`
follows the same pattern as relationships — always tied to the `Event`
a memory is about. `economy.spend`/`deposit`/`transfer` are the only way
`house_treasuries.gold` changes, and `spend` enforces solvency.
"""

from westeros_sim.application.services.economy import (
    check_solvency,
    deposit,
    get_treasury,
    spend,
    transfer,
)
from westeros_sim.application.services.knowledge import (
    get_belief,
    get_claim,
    get_claim_by_subject_predicate,
    record_belief,
)
from westeros_sim.application.services.memory import (
    form_memory,
    list_memories,
    retrieve_relevant_memories,
)
from westeros_sim.application.services.movement import load_route_graph, start_travel
from westeros_sim.application.services.relationships import (
    apply_relationship_change,
    get_relationship,
    get_relationship_history,
)

__all__ = [
    "apply_relationship_change",
    "check_solvency",
    "deposit",
    "form_memory",
    "get_belief",
    "get_claim",
    "get_claim_by_subject_predicate",
    "get_relationship",
    "get_relationship_history",
    "get_treasury",
    "list_memories",
    "load_route_graph",
    "record_belief",
    "retrieve_relevant_memories",
    "spend",
    "start_travel",
    "transfer",
]
