"""Implementation Spec 017: the domain functions behind §31's expanded
diplomatic offer terms — title transfer, marriage/betrothal, and sending
a hostage. CLAUDE.md rule 3's own named example (`transfer_title`) is
covered directly here, one layer below the `make_diplomatic_offer`
command that's the only thing allowed to call it."""

from __future__ import annotations

import pytest
from sqlalchemy.orm import Session

from westeros_sim.application.services.hostages import send_hostage
from westeros_sim.application.services.marriages import (
    create_betrothal,
    create_marriage,
    get_active_marriage,
)
from westeros_sim.application.services.titles import get_title_holder, transfer_title
from westeros_sim.domain.errors import PreconditionError
from westeros_sim.domain.events import Event
from westeros_sim.domain.time import GameDate
from westeros_sim.persistence.models.characters import CharacterRow, CharacterStateRow
from westeros_sim.persistence.models.titles import TitleHolderRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction


def _event(id_suffix: str = "1") -> Event:
    return Event(
        id=f"evt_dipexp_{id_suffix}",
        type="diplomatic_agreement",
        occurred_on=GameDate(year=130, moon=1, day=6),
    )


def _add_corlys(engine, *, house_id: str = "house_velaryon") -> None:
    with Session(engine) as session:
        session.add(
            CharacterRow(
                id="corlys", name="Corlys Velaryon", sex="male", birth_year=53,
                house_id=house_id,
            )
        )
        session.flush()
        session.add(
            CharacterStateRow(
                character_id="corlys", alive=True, location_id="dragonstone", health=0.6
            )
        )
        session.commit()


def test_transfer_title_moves_the_holder(seeded_engine) -> None:
    _add_corlys(seeded_engine)
    with Session(seeded_engine) as session:
        session.add(TitleHolderRow(title_id="lord_of_the_tides", holder_character_id="jacaerys"))
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        event = _event()
        tx.append_event(event)
        transfer_title(
            tx, title_id="lord_of_the_tides", from_character_id="jacaerys",
            to_character_id="corlys", source_event=event,
        )
        tx.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        holder = get_title_holder(tx, "lord_of_the_tides")
        assert holder.holder_character_id == "corlys"


def test_transfer_title_rejects_a_sender_who_does_not_hold_it(seeded_engine) -> None:
    _add_corlys(seeded_engine)
    with Session(seeded_engine) as session:
        session.add(TitleHolderRow(title_id="lord_of_the_tides", holder_character_id="corlys"))
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        event = _event()
        tx.append_event(event)
        with pytest.raises(PreconditionError, match="does not hold"):
            transfer_title(
                tx, title_id="lord_of_the_tides", from_character_id="jacaerys",
                to_character_id="corlys", source_event=event,
            )


def test_create_marriage_marries_both_characters(seeded_engine) -> None:
    _add_corlys(seeded_engine)
    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        event = _event()
        tx.append_event(event)
        create_marriage(tx, spouse_a_id="jacaerys", spouse_b_id="corlys", source_event=event)
        tx.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        assert get_active_marriage(tx, "jacaerys") is not None
        assert get_active_marriage(tx, "corlys") is not None


def test_cannot_marry_someone_already_married(seeded_engine) -> None:
    _add_corlys(seeded_engine)
    with Session(seeded_engine) as session:
        session.add(
            CharacterRow(id="baela", name="Baela Targaryen", sex="female", birth_year=114)
        )
        session.flush()
        session.add(
            CharacterStateRow(
                character_id="baela", alive=True, location_id="dragonstone", health=0.9
            )
        )
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        event = _event()
        tx.append_event(event)
        create_marriage(tx, spouse_a_id="jacaerys", spouse_b_id="baela", source_event=event)
        tx.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        event = _event("2")
        tx.append_event(event)
        with pytest.raises(PreconditionError, match="already married"):
            create_marriage(tx, spouse_a_id="jacaerys", spouse_b_id="corlys", source_event=event)


def test_betrothal_does_not_block_a_later_marriage_to_the_same_person(seeded_engine) -> None:
    _add_corlys(seeded_engine)
    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        event = _event()
        tx.append_event(event)
        create_betrothal(tx, spouse_a_id="jacaerys", spouse_b_id="corlys", source_event=event)
        tx.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        event = _event("2")
        tx.append_event(event)
        create_marriage(tx, spouse_a_id="jacaerys", spouse_b_id="corlys", source_event=event)
        tx.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        assert get_active_marriage(tx, "jacaerys") is not None


def test_send_hostage_relocates_and_marks_custody(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        char = session.get(CharacterRow, "jacaerys")
        char.house_id = "house_targaryen"
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        event = _event()
        tx.append_event(event)
        send_hostage(
            tx, character_id="jacaerys", sender_house_id="house_targaryen",
            to_house_id="house_velaryon", to_location_id="driftmark", source_event=event,
        )
        tx.commit()

    with Session(seeded_engine) as session:
        state = session.get(CharacterStateRow, "jacaerys")
        assert state.held_by_house_id == "house_velaryon"
        assert state.location_id == "driftmark"


def test_send_hostage_rejects_a_character_not_of_the_senders_house(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        char = session.get(CharacterRow, "jacaerys")
        char.house_id = "house_targaryen"
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        event = _event()
        tx.append_event(event)
        with pytest.raises(PreconditionError, match="does not belong"):
            send_hostage(
                tx, character_id="jacaerys", sender_house_id="house_velaryon",
                to_house_id="house_targaryen", to_location_id="driftmark", source_event=event,
            )


def test_send_hostage_rejects_a_hostage_already_held_elsewhere(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        char = session.get(CharacterRow, "jacaerys")
        char.house_id = "house_targaryen"
        state = session.get(CharacterStateRow, "jacaerys")
        state.held_by_house_id = "house_hightower"
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        event = _event()
        tx.append_event(event)
        with pytest.raises(PreconditionError, match="already held"):
            send_hostage(
                tx, character_id="jacaerys", sender_house_id="house_targaryen",
                to_house_id="house_velaryon", to_location_id="driftmark", source_event=event,
            )
