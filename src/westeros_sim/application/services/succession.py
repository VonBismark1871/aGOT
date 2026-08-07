"""Automatic title succession on death (docs/architecture.md §28-29,
Implementation Spec 024). `resolve_succession_on_death` is called
wherever a character actually dies (today: `simulation.intrigue.run_
plot_tick`'s successful assassination branch) — every title the
deceased held is checked against `domain.family.succession.resolve_
heir`; found or not, nothing here decides who dies, only what becomes
of what they held. Reuses `application.services.titles.transfer_title`
for the actual transfer — CLAUDE.md rule 3's own named example, still
the only way `title_holders` ever changes.
"""

from __future__ import annotations

import uuid

from sqlalchemy import or_, select

from westeros_sim.application.services.titles import transfer_title
from westeros_sim.domain.events import Event
from westeros_sim.domain.family.succession import HeirCandidate, resolve_heir
from westeros_sim.domain.time import GameDate
from westeros_sim.persistence.models.characters import CharacterRow, CharacterStateRow
from westeros_sim.persistence.models.titles import TitleHolderRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction


def resolve_succession_on_death(
    tx: SqlAlchemyWorldTransaction, *, deceased_id: str, occurred_on: GameDate
) -> list[Event]:
    session = tx.session
    held_titles = session.execute(
        select(TitleHolderRow).where(TitleHolderRow.holder_character_id == deceased_id)
    ).scalars().all()
    if not held_titles:
        return []

    children = session.execute(
        select(CharacterRow).where(
            or_(CharacterRow.father_id == deceased_id, CharacterRow.mother_id == deceased_id)
        )
    ).scalars().all()
    candidates: list[HeirCandidate] = []
    for child in children:
        state = session.get(CharacterStateRow, child.id)
        if state is None or not state.alive or child.birth_year is None:
            continue
        candidates.append(
            HeirCandidate(
                character_id=child.id,
                sex=child.sex,
                birth_date=GameDate(
                    year=child.birth_year,
                    moon=child.birth_moon or 1,
                    day=child.birth_day or 1,
                ),
            )
        )

    events: list[Event] = []
    for holder_row in held_titles:
        heir_id = resolve_heir(succession_law=holder_row.succession_law, candidates=candidates)
        if heir_id is None:
            continue
        title_id = holder_row.title_id
        event = Event(
            id=f"evt_{uuid.uuid4().hex}",
            type="title_inherited",
            occurred_on=occurred_on,
            actor_ids=(deceased_id, heir_id),
            payload={
                "title_id": title_id,
                "from_character_id": deceased_id,
                "to_character_id": heir_id,
            },
        )
        transfer_title(
            tx,
            title_id=title_id,
            from_character_id=deceased_id,
            to_character_id=heir_id,
            source_event=event,
        )
        events.append(event)
    return events
