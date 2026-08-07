"""Conceiving a child (docs/architecture.md §31, Implementation Spec
024). `conceive_child` is the only way a new `CharacterRow` is written
mid-campaign — every other character comes from lore at bootstrap
(`scenarios.loader`). Reached only from `simulation.family.run_family_
tick`, for a marriage that's still active and whose spouses are both
alive.
"""

from __future__ import annotations

import uuid

from westeros_sim.domain.errors import PreconditionError
from westeros_sim.domain.family.heirs import pick_given_name, surname_for_house
from westeros_sim.domain.time import GameDate
from westeros_sim.persistence.models.characters import CharacterRow, CharacterStateRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction


def conceive_child(
    tx: SqlAlchemyWorldTransaction,
    *,
    father_id: str,
    mother_id: str,
    location_id: str,
    sex: str,
    occurred_on: GameDate,
    given_name_roll: float,
) -> CharacterRow:
    session = tx.session
    father = session.get(CharacterRow, father_id)
    father_state = session.get(CharacterStateRow, father_id)
    if father is None or father_state is None or not father_state.alive:
        raise PreconditionError(f"{father_id!r} cannot father a child: not alive or unknown")
    mother = session.get(CharacterRow, mother_id)
    mother_state = session.get(CharacterStateRow, mother_id)
    if mother is None or mother_state is None or not mother_state.alive:
        raise PreconditionError(f"{mother_id!r} cannot bear a child: not alive or unknown")

    house_id = father.house_id if father.house_id is not None else mother.house_id
    given_name = pick_given_name(sex=sex, random_roll=given_name_roll)
    surname = surname_for_house(house_id)
    name = f"{given_name} {surname}" if surname else given_name

    child_id = f"character_{uuid.uuid4().hex}"
    child = CharacterRow(
        id=child_id,
        name=name,
        sex=sex,
        birth_year=occurred_on.year,
        birth_moon=occurred_on.moon,
        birth_day=occurred_on.day,
        house_id=house_id,
        father_id=father_id,
        mother_id=mother_id,
    )
    session.add(child)
    session.flush()  # character must exist before character_state's FK
    session.add(
        CharacterStateRow(character_id=child_id, alive=True, location_id=location_id, health=1.0)
    )
    return child
