"""Commands: the only way anything is allowed to change world state.

See docs/architecture.md §41-§44. `travel`/`advance_time` (Spec 006) are
implemented; more concrete commands (`make_diplomatic_offer`, ...) are
added per-context by later specs.
"""

from westeros_sim.application.commands.advance_time import AdvanceTimeHandler
from westeros_sim.application.commands.base import (
    Command,
    CommandHandler,
    CommandResult,
    execute_command,
)
from westeros_sim.application.commands.travel import TravelHandler

__all__ = [
    "AdvanceTimeHandler",
    "Command",
    "CommandHandler",
    "CommandResult",
    "TravelHandler",
    "execute_command",
]
