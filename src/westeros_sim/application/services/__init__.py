"""Internal services `CommandHandler`s call, as opposed to `Command`s
Claude can invoke directly (docs/architecture.md §41's distinction between
AI-facing tools and domain functions).

`relationships.apply_relationship_change` is the concrete example CLAUDE.md
rule 3 has in mind: there is no `change_relationship` MCP tool, and there
never will be — only this function, called from inside a handler, tied to
the `Event` that justifies the change.
"""

from westeros_sim.application.services.relationships import (
    apply_relationship_change,
    get_relationship,
    get_relationship_history,
)

__all__ = [
    "apply_relationship_change",
    "get_relationship",
    "get_relationship_history",
]
