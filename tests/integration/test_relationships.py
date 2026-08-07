"""Implementation Spec 009: relationships are directed, multidimensional,
and every change is tied to a real `Event` with an explanation — verified
against a real SQLite file (including that the event/relationship-change
FK ordering the service depends on actually holds, per
`SqlAlchemyWorldTransaction.append_event`'s flush)."""

from __future__ import annotations

import pytest
from sqlalchemy.orm import Session

from westeros_sim.application.services.relationships import (
    apply_relationship_change,
    get_relationship,
    get_relationship_history,
)
from westeros_sim.domain.events import Event
from westeros_sim.domain.relationships import MAX_VALUE
from westeros_sim.domain.time import GameDate
from westeros_sim.persistence.models.characters import CharacterRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction


def _event(id_suffix: str = "1") -> Event:
    return Event(
        id=f"evt_rel_{id_suffix}",
        type="diplomatic_agreement",
        occurred_on=GameDate(year=130, moon=1, day=6),
        actor_ids=("jacaerys", "corlys"),
    )


@pytest.fixture
def with_corlys(seeded_engine):
    """`seeded_engine` only creates jacaerys; relationships need a second
    character to point at."""
    with Session(seeded_engine) as session:
        session.add(CharacterRow(id="corlys", name="Corlys Velaryon", sex="male"))
        session.commit()
    return seeded_engine


def test_first_change_creates_the_relationship_row(with_corlys) -> None:
    with Session(with_corlys) as session:
        tx = SqlAlchemyWorldTransaction(session)
        event = _event()
        tx.append_event(event)
        row = apply_relationship_change(
            tx,
            source_event=event,
            subject_id="corlys",
            object_id="jacaerys",
            dimension="trust",
            delta=15.0,
            reason="Jacaerys promised to rebuild the Velaryon fleet.",
        )
        assert row.trust == 15.0
        tx.commit()

    with Session(with_corlys) as session:
        tx = SqlAlchemyWorldTransaction(session)
        relationship = get_relationship(tx, "corlys", "jacaerys")
        assert relationship is not None
        assert relationship.trust == 15.0
        assert relationship.affection == 0.0  # untouched dimensions default to 0

        # relationship is directed: the reverse pair doesn't exist
        assert get_relationship(tx, "jacaerys", "corlys") is None


def test_repeated_changes_accumulate_and_clamp(with_corlys) -> None:
    with Session(with_corlys) as session:
        tx = SqlAlchemyWorldTransaction(session)
        for i in range(20):
            event = _event(str(i))
            tx.append_event(event)
            apply_relationship_change(
                tx,
                source_event=event,
                subject_id="corlys",
                object_id="jacaerys",
                dimension="trust",
                delta=10.0,
                reason=f"increment {i}",
            )
        tx.commit()

    with Session(with_corlys) as session:
        tx = SqlAlchemyWorldTransaction(session)
        relationship = get_relationship(tx, "corlys", "jacaerys")
        assert relationship.trust == MAX_VALUE  # 200 requested, clamped to 100

        history = get_relationship_history(tx, "corlys", "jacaerys")
        assert len(history) == 20
        assert history[0].reason == "increment 0"
        assert history[-1].new_value == MAX_VALUE


def test_rejects_unknown_dimension(with_corlys) -> None:
    with Session(with_corlys) as session:
        tx = SqlAlchemyWorldTransaction(session)
        event = _event()
        tx.append_event(event)
        with pytest.raises(ValueError, match="unknown relationship dimension"):
            apply_relationship_change(
                tx,
                source_event=event,
                subject_id="corlys",
                object_id="jacaerys",
                dimension="loyalty",  # not one of the six blueprint dimensions
                delta=1.0,
                reason="typo",
            )


def test_rejects_self_relationship(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        event = _event()
        tx.append_event(event)
        with pytest.raises(ValueError, match="cannot have a relationship with themselves"):
            apply_relationship_change(
                tx,
                source_event=event,
                subject_id="jacaerys",
                object_id="jacaerys",
                dimension="trust",
                delta=1.0,
                reason="nonsense",
            )
