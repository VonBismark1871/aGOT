"""Commands: the only way anything is allowed to change world state.

See docs/architecture.md §41-§44. Concrete commands (`Travel`,
`MakeDiplomaticOffer`, `AdvanceTime`, ...) are added per-context starting
with Implementation Spec 002.
"""

from westeros_sim.application.commands.base import (
    Command,
    CommandHandler,
    CommandResult,
    execute_command,
)

__all__ = [
    "Command",
    "CommandHandler",
    "CommandResult",
    "execute_command",
]
