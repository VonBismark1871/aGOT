"""Read-only repository helpers over a `Session`.

These are used by query handlers (`application/queries`) and by tests —
never by command handlers, which mutate exclusively through a
`WorldTransaction` (CLAUDE.md rule 2).
"""

from westeros_sim.persistence.repositories.characters import (
    get_character,
    get_character_state,
    list_characters,
)
from westeros_sim.persistence.repositories.events import list_events
from westeros_sim.persistence.repositories.goals import list_goals
from westeros_sim.persistence.repositories.locations import get_location, list_locations

__all__ = [
    "get_character",
    "get_character_state",
    "get_location",
    "list_characters",
    "list_events",
    "list_goals",
    "list_locations",
]
