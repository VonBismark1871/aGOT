"""`kill_character` (docs/architecture.md §41, Implementation Spec 018).

§41 names `kill_character()` explicitly among the domain functions that
must exist only inside the engine, never as an AI-facing tool — this is
the first place anything actually calls it. Reached only from a
completed, successful assassination attempt (`simulation.intrigue.
run_plot_tick`), always tied to the `Event` that justifies it, same
pattern as every other mutation in this codebase.
"""

from __future__ import annotations

from westeros_sim.domain.errors import PreconditionError
from westeros_sim.domain.events import Event
from westeros_sim.persistence.models.characters import CharacterStateRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction


def kill_character(
    tx: SqlAlchemyWorldTransaction, *, character_id: str, reason: str, source_event: Event
) -> CharacterStateRow:
    state = tx.session.get(CharacterStateRow, character_id)
    if state is None or not state.alive:
        raise PreconditionError(f"{character_id!r} cannot be killed: not alive or unknown")
    state.alive = False
    state.location_id = None
    state.current_activity = None
    return state
