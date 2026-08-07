"""Commands: the only way anything is allowed to change world state.

See docs/architecture.md §41-§44. `travel`/`advance_time` (Spec 006),
`make_diplomatic_offer` (Spec 013), and `raise_army`/`move_army`/
`engage_battle` (Spec 016) are implemented; more concrete commands are
added per-context by later specs.
"""

from westeros_sim.application.commands.advance_time import AdvanceTimeHandler
from westeros_sim.application.commands.base import (
    Command,
    CommandHandler,
    CommandResult,
    execute_command,
)
from westeros_sim.application.commands.diplomacy import MakeDiplomaticOfferHandler
from westeros_sim.application.commands.military import (
    EngageBattleHandler,
    MoveArmyHandler,
    RaiseArmyHandler,
)
from westeros_sim.application.commands.travel import TravelHandler

__all__ = [
    "AdvanceTimeHandler",
    "Command",
    "CommandHandler",
    "CommandResult",
    "EngageBattleHandler",
    "MakeDiplomaticOfferHandler",
    "MoveArmyHandler",
    "RaiseArmyHandler",
    "TravelHandler",
    "execute_command",
]
