from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from westeros_sim.persistence.models.goals import GoalRow


def list_goals(session: Session, character_id: str) -> list[GoalRow]:
    stmt = select(GoalRow).where(GoalRow.character_id == character_id)
    return list(session.execute(stmt).scalars().all())
