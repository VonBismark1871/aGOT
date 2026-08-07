"""Sending a diplomatic hostage (docs/architecture.md §31, Implementation
Spec 017). `send_hostage` is the only way `character_state.
held_by_house_id` changes — a voluntary guarantee (a family member sent
to live at another house's court), not a captured prisoner: nothing here
models coercion, escape, or ransom, and the hostage stays fully `alive`
throughout. `application.services.relationships`'s `apply_relationship_
change` is still what any diplomatic consequence goes through.
"""

from __future__ import annotations

from westeros_sim.domain.errors import PreconditionError
from westeros_sim.domain.events import Event
from westeros_sim.persistence.models.characters import CharacterRow, CharacterStateRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction


def send_hostage(
    tx: SqlAlchemyWorldTransaction,
    *,
    character_id: str,
    sender_house_id: str,
    to_house_id: str,
    to_location_id: str,
    source_event: Event,
) -> CharacterStateRow:
    session = tx.session
    character = session.get(CharacterRow, character_id)
    state = session.get(CharacterStateRow, character_id)
    if character is None or state is None or not state.alive:
        raise PreconditionError(f"{character_id!r} cannot be sent as a hostage: not alive")
    if character.house_id != sender_house_id:
        raise PreconditionError(
            f"{character_id!r} does not belong to house {sender_house_id!r} "
            "and cannot be offered as its hostage"
        )
    if state.held_by_house_id is not None:
        raise PreconditionError(f"{character_id!r} is already held by another house")

    state.held_by_house_id = to_house_id
    state.location_id = to_location_id
    return state
