"""Commands: the only way anything is allowed to change world state.

See docs/architecture.md §41-§44. `travel`/`advance_time` (Spec 006),
`make_diplomatic_offer` (Spec 013, expanded Spec 017), `raise_army`/
`move_army`/`engage_battle` (Spec 016), `start_assassination_plot`
(Spec 018), `start_spy_mission` (Spec 019), `speak_to` (Spec 021), and
`start_siege` (Spec 022) are implemented; more concrete commands are
added per-context by later specs.
"""

from westeros_sim.application.commands.advance_time import AdvanceTimeHandler
from westeros_sim.application.commands.base import (
    Command,
    CommandHandler,
    CommandResult,
    execute_command,
)
from westeros_sim.application.commands.dialogue import SpeakToHandler
from westeros_sim.application.commands.diplomacy import MakeDiplomaticOfferHandler
from westeros_sim.application.commands.espionage import StartSpyMissionHandler
from westeros_sim.application.commands.intrigue import StartAssassinationPlotHandler
from westeros_sim.application.commands.military import (
    EngageBattleHandler,
    MoveArmyHandler,
    RaiseArmyHandler,
)
from westeros_sim.application.commands.siege import StartSiegeHandler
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
    "SpeakToHandler",
    "StartAssassinationPlotHandler",
    "StartSiegeHandler",
    "StartSpyMissionHandler",
    "TravelHandler",
    "execute_command",
]
