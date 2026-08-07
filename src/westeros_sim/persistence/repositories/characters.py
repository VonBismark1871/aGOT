from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from westeros_sim.persistence.models.characters import CharacterRow, CharacterStateRow


def get_character(session: Session, character_id: str) -> CharacterRow | None:
    return session.get(CharacterRow, character_id)


def get_character_state(session: Session, character_id: str) -> CharacterStateRow | None:
    return session.get(CharacterStateRow, character_id)


def list_characters(session: Session) -> list[CharacterRow]:
    return list(session.execute(select(CharacterRow)).scalars().all())
