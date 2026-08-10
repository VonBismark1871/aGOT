"""Releasing a captured prisoner (docs/architecture.md §31, §35,
Implementation Spec 023). `release_prisoner` is the only way a captured
character's `character_state.held_by_house_id` is cleared — the release
side of the same field `application.services.hostages.send_hostage` and
a battle's commander capture (`application.services.military._maybe_
capture_commander`) write. Freedom doesn't teleport: the released
character stays exactly where they were held; getting home again is an
ordinary `travel` like anyone else's.
"""

from __future__ import annotations

from westeros_sim.domain.errors import PreconditionError
from westeros_sim.domain.events import Event
from westeros_sim.persistence.models.characters import CharacterStateRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction


def release_prisoner(
    tx: SqlAlchemyWorldTransaction,
    *,
    character_id: str,
    releasing_house_id: str,
    source_event: Event,
) -> CharacterStateRow:
    state = tx.session.get(CharacterStateRow, character_id)
    if state is None or not state.alive:
        raise PreconditionError(f"{character_id!r} cannot be released: not alive or unknown")
    if state.held_by_house_id != releasing_house_id:
        raise PreconditionError(
            f"{releasing_house_id!r} does not hold {character_id!r} captive"
        )
    state.held_by_house_id = None
    return state
