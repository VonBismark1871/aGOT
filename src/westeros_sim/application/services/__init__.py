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
`military.raise_army`/`start_army_movement`/`resolve_battle_between_armies`
are the only way `armies`/`dragon_state` rows change. `titles.
transfer_title`, `marriages.create_marriage`/`create_betrothal`, and
`hostages.send_hostage` are the only way `title_holders`/`marriages`/
`character_state.held_by_house_id` change (Spec 017) — all three are
CLAUDE.md rule 3's named examples of domain functions the AI must never
call directly. `characters.kill_character` (Spec 018) is another —
§41 lists `kill_character()` by name — reached only from a completed,
successful assassination plot (`simulation.intrigue.run_plot_tick`).
`secrets.record_secret_knowledge` and `rumors.create_rumor` (Spec 019)
are the only way `secret_knowledge`/`rumors` rows are written — reached
only from a succeeded espionage mission (`simulation.espionage.
run_mission_tick`). `siege.start_siege` (Spec 022) is the only way a
`SiegeRow` is created; `locations.controlling_house_id` only ever
changes from a succeeded siege tick (`simulation.siege.run_siege_tick`).
`prisoners.release_prisoner` (Spec 023) is the release side of
`character_state.held_by_house_id` — the capture side is `military.
resolve_battle_between_armies`, reached only from a routed loss.
`family.conceive_child` (Spec 024) is the only way a new `CharacterRow`
is written mid-campaign, reached only from `simulation.family.run_
family_tick`; `succession.resolve_succession_on_death` is the only path
that calls `titles.transfer_title` without a diplomatic offer behind
it, reached only from an actual death.
"""

from westeros_sim.application.services.characters import kill_character
from westeros_sim.application.services.economy import (
    check_solvency,
    deposit,
    get_treasury,
    spend,
    transfer,
)
from westeros_sim.application.services.espionage import get_mission, start_spy_mission
from westeros_sim.application.services.family import conceive_child
from westeros_sim.application.services.hostages import send_hostage
from westeros_sim.application.services.knowledge import (
    get_belief,
    get_claim,
    get_claim_by_subject_predicate,
    record_belief,
)
from westeros_sim.application.services.marriages import (
    create_betrothal,
    create_marriage,
    get_active_marriage,
)
from westeros_sim.application.services.memory import (
    form_memory,
    list_memories,
    retrieve_relevant_memories,
)
from westeros_sim.application.services.military import (
    complete_army_arrival,
    get_army,
    list_armies_at_location,
    load_dragon,
    raise_army,
    resolve_battle_between_armies,
    start_army_movement,
)
from westeros_sim.application.services.movement import load_route_graph, start_travel
from westeros_sim.application.services.prisoners import release_prisoner
from westeros_sim.application.services.relationships import (
    apply_relationship_change,
    get_relationship,
    get_relationship_history,
)
from westeros_sim.application.services.rumors import (
    create_rumor,
    has_rumor_reached,
    list_rumors_at_location,
)
from westeros_sim.application.services.secrets import (
    get_secret,
    get_secret_knowledge,
    record_secret_knowledge,
)
from westeros_sim.application.services.siege import (
    get_active_siege_for_army,
    get_siege,
    start_siege,
)
from westeros_sim.application.services.succession import resolve_succession_on_death
from westeros_sim.application.services.titles import get_title_holder, transfer_title

__all__ = [
    "apply_relationship_change",
    "check_solvency",
    "complete_army_arrival",
    "conceive_child",
    "create_betrothal",
    "create_marriage",
    "create_rumor",
    "deposit",
    "form_memory",
    "get_active_marriage",
    "get_active_siege_for_army",
    "get_army",
    "get_belief",
    "get_claim",
    "get_claim_by_subject_predicate",
    "get_mission",
    "get_relationship",
    "get_relationship_history",
    "get_secret",
    "get_secret_knowledge",
    "get_siege",
    "get_title_holder",
    "get_treasury",
    "has_rumor_reached",
    "kill_character",
    "list_armies_at_location",
    "list_memories",
    "list_rumors_at_location",
    "load_dragon",
    "load_route_graph",
    "raise_army",
    "record_belief",
    "record_secret_knowledge",
    "release_prisoner",
    "resolve_battle_between_armies",
    "resolve_succession_on_death",
    "retrieve_relevant_memories",
    "send_hostage",
    "spend",
    "start_army_movement",
    "start_siege",
    "start_spy_mission",
    "start_travel",
    "transfer",
    "transfer_title",
]
