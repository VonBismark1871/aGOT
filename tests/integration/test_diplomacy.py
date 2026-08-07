"""Implementation Spec 013: make_diplomatic_offer is the first command
whose effects reach the relationship system — this is §78's own worked
example made real."""

from __future__ import annotations

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from westeros_sim.application.commands.base import Command, execute_command
from westeros_sim.application.commands.diplomacy import MakeDiplomaticOfferHandler
from westeros_sim.application.services.marriages import get_active_marriage
from westeros_sim.application.services.relationships import (
    apply_relationship_change,
    get_relationship,
)
from westeros_sim.domain.errors import PreconditionError
from westeros_sim.domain.events import Event
from westeros_sim.domain.time import GameDate
from westeros_sim.persistence.models.characters import CharacterRow, CharacterStateRow
from westeros_sim.persistence.models.houses import HouseTreasuryRow
from westeros_sim.persistence.models.scheduled_events import ScheduledEventRow
from westeros_sim.persistence.models.titles import TitleHolderRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction


def _offer(recipient_id: str = "corlys", **terms) -> Command:
    return Command(
        command_id="cmd_offer",
        type="make_diplomatic_offer",
        actor_id="jacaerys",
        idempotency_key="idem_offer",
        payload={"recipient_id": recipient_id, "terms": terms},
    )


@pytest.fixture
def with_corlys(seeded_engine):
    with Session(seeded_engine) as session:
        jace = session.get(CharacterRow, "jacaerys")
        jace.house_id = "house_targaryen"
        session.add(
            CharacterRow(
                id="corlys",
                name="Corlys Velaryon",
                sex="male",
                birth_year=53,
                house_id="house_velaryon",
            )
        )
        session.flush()
        session.add(
            CharacterStateRow(
                character_id="corlys", alive=True, location_id="dragonstone", health=0.6
            )
        )
        session.add(HouseTreasuryRow(house_id="house_targaryen", gold=1000.0))
        session.add(HouseTreasuryRow(house_id="house_velaryon", gold=50.0))
        session.commit()
    return seeded_engine


def _seed_favorable_relationship(engine) -> None:
    """Corlys's starting disposition toward Jace, favorable enough that a
    generous offer should be accepted."""
    with Session(engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        seed_event = Event(
            id="evt_seed",
            type="meeting",
            occurred_on=GameDate(year=130, moon=1, day=6),
            actor_ids=("corlys", "jacaerys"),
        )
        tx.append_event(seed_event)
        apply_relationship_change(
            tx,
            source_event=seed_event,
            subject_id="corlys",
            object_id="jacaerys",
            dimension="trust",
            delta=25.0,
            reason="Kinship and shared grief.",
        )
        apply_relationship_change(
            tx,
            source_event=seed_event,
            subject_id="corlys",
            object_id="jacaerys",
            dimension="respect",
            delta=15.0,
            reason="Kinship and shared grief.",
        )
        tx.commit()


def test_generous_offer_to_a_favorable_relationship_is_accepted(with_corlys) -> None:
    _seed_favorable_relationship(with_corlys)

    with Session(with_corlys) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result = execute_command(
            _offer(recognition=True, gold_promised=200.0),
            MakeDiplomaticOfferHandler(),
            tx,
        )
        assert result.status == "success"

    with Session(with_corlys) as session:
        tx = SqlAlchemyWorldTransaction(session)
        corlys_to_jace = get_relationship(tx, "corlys", "jacaerys")
        assert corlys_to_jace.trust > 25.0  # increased further by acceptance
        assert corlys_to_jace.respect > 15.0

        jace_to_corlys = get_relationship(tx, "jacaerys", "corlys")
        assert jace_to_corlys is not None
        assert jace_to_corlys.obligation > 0.0  # Jace now owes Corlys


def test_accepted_gold_offer_actually_moves_gold_between_treasuries(with_corlys) -> None:
    _seed_favorable_relationship(with_corlys)

    with Session(with_corlys) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result = execute_command(
            _offer(recognition=True, gold_promised=200.0),
            MakeDiplomaticOfferHandler(),
            tx,
        )
        assert result.status == "success"

    with Session(with_corlys) as session:
        from westeros_sim.persistence.models.houses import HouseTreasuryRow

        targaryen = session.get(HouseTreasuryRow, "house_targaryen")
        velaryon = session.get(HouseTreasuryRow, "house_velaryon")
        assert targaryen.gold == 800.0  # 1000 - 200
        assert velaryon.gold == 250.0  # 50 + 200


def test_gold_offer_beyond_treasury_is_rejected_before_evaluation(with_corlys) -> None:
    _seed_favorable_relationship(with_corlys)

    with Session(with_corlys) as session:
        tx = SqlAlchemyWorldTransaction(session)
        with pytest.raises(PreconditionError, match="cannot afford"):
            execute_command(
                _offer(recognition=True, gold_promised=10_000.0),
                MakeDiplomaticOfferHandler(),
                tx,
            )

    with Session(with_corlys) as session:
        from westeros_sim.persistence.models.houses import HouseTreasuryRow

        # nothing moved — the check happens before persuasion is even evaluated
        assert session.get(HouseTreasuryRow, "house_targaryen").gold == 1000.0
        assert session.get(HouseTreasuryRow, "house_velaryon").gold == 50.0


def test_empty_offer_is_rejected_even_with_a_favorable_relationship(with_corlys) -> None:
    _seed_favorable_relationship(with_corlys)

    with Session(with_corlys) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result = execute_command(_offer(), MakeDiplomaticOfferHandler(), tx)
        assert result.status == "failure"


def test_offer_to_hostile_recipient_with_weak_terms_is_rejected(with_corlys) -> None:
    with Session(with_corlys) as session:
        tx = SqlAlchemyWorldTransaction(session)
        seed_event = Event(
            id="evt_hostile",
            type="betrayal",
            occurred_on=GameDate(year=130, moon=1, day=6),
            actor_ids=("corlys", "jacaerys"),
        )
        tx.append_event(seed_event)
        apply_relationship_change(
            tx,
            source_event=seed_event,
            subject_id="corlys",
            object_id="jacaerys",
            dimension="resentment",
            delta=80.0,
            reason="A grievous slight.",
        )
        tx.commit()

    with Session(with_corlys) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result = execute_command(
            _offer(non_aggression=True), MakeDiplomaticOfferHandler(), tx
        )
        assert result.status == "failure"


def test_offer_to_dead_recipient_is_rejected(with_corlys) -> None:
    with Session(with_corlys) as session:
        state = session.get(CharacterStateRow, "corlys")
        state.alive = False
        state.location_id = None
        session.commit()

    with Session(with_corlys) as session:
        tx = SqlAlchemyWorldTransaction(session)
        with pytest.raises(PreconditionError):
            execute_command(_offer(recognition=True), MakeDiplomaticOfferHandler(), tx)


def test_offer_to_self_is_rejected(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        with pytest.raises(PreconditionError, match="yourself"):
            execute_command(
                _offer(recipient_id="jacaerys", recognition=True),
                MakeDiplomaticOfferHandler(),
                tx,
            )


# --- Implementation Spec 017: expanded offer terms ---------------------


def test_accepted_title_offer_actually_transfers_the_title(with_corlys) -> None:
    _seed_favorable_relationship(with_corlys)
    with Session(with_corlys) as session:
        session.add(TitleHolderRow(title_id="lord_of_the_tides", holder_character_id="jacaerys"))
        session.commit()

    with Session(with_corlys) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result = execute_command(
            _offer(title_offered="lord_of_the_tides"), MakeDiplomaticOfferHandler(), tx
        )
        assert result.status == "success"

    with Session(with_corlys) as session:
        holder = session.get(TitleHolderRow, "lord_of_the_tides")
        assert holder.holder_character_id == "corlys"


def test_title_offer_is_rejected_before_evaluation_if_sender_does_not_hold_it(
    with_corlys,
) -> None:
    _seed_favorable_relationship(with_corlys)
    with Session(with_corlys) as session:
        session.add(TitleHolderRow(title_id="lord_of_the_tides", holder_character_id="corlys"))
        session.commit()

    with Session(with_corlys) as session:
        tx = SqlAlchemyWorldTransaction(session)
        with pytest.raises(PreconditionError, match="does not hold"):
            execute_command(
                _offer(title_offered="lord_of_the_tides"), MakeDiplomaticOfferHandler(), tx
            )


def test_accepted_marriage_offer_marries_both_characters(with_corlys) -> None:
    _seed_favorable_relationship(with_corlys)

    with Session(with_corlys) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result = execute_command(
            _offer(marriage_offered=True), MakeDiplomaticOfferHandler(), tx
        )
        assert result.status == "success"

    with Session(with_corlys) as session:
        tx = SqlAlchemyWorldTransaction(session)
        assert get_active_marriage(tx, "jacaerys") is not None
        assert get_active_marriage(tx, "corlys") is not None
        jace_to_corlys = get_relationship(tx, "jacaerys", "corlys")
        assert jace_to_corlys.affection > 0.0


def test_accepted_marriage_offer_schedules_a_family_tick(with_corlys) -> None:
    _seed_favorable_relationship(with_corlys)

    with Session(with_corlys) as session:
        tx = SqlAlchemyWorldTransaction(session)
        execute_command(_offer(marriage_offered=True), MakeDiplomaticOfferHandler(), tx)

    with Session(with_corlys) as session:
        [scheduled] = session.execute(
            select(ScheduledEventRow).where(ScheduledEventRow.type == "family_tick")
        ).scalars().all()
        assert scheduled.payload["marriage_id"] is not None


def test_accepted_betrothal_does_not_schedule_a_family_tick(with_corlys) -> None:
    _seed_favorable_relationship(with_corlys)

    with Session(with_corlys) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result = execute_command(
            _offer(betrothal_offered=True), MakeDiplomaticOfferHandler(), tx
        )
        assert result.status == "success"

    with Session(with_corlys) as session:
        scheduled = session.execute(
            select(ScheduledEventRow).where(ScheduledEventRow.type == "family_tick")
        ).scalars().all()
        assert scheduled == []


def test_marriage_offer_is_rejected_if_sender_already_married(with_corlys) -> None:
    _seed_favorable_relationship(with_corlys)
    with Session(with_corlys) as session:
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

    with Session(with_corlys) as session:
        tx = SqlAlchemyWorldTransaction(session)
        event = Event(
            id="evt_prior_marriage", type="diplomatic_agreement",
            occurred_on=GameDate(year=130, moon=1, day=6),
        )
        tx.append_event(event)
        from westeros_sim.application.services.marriages import create_marriage

        create_marriage(tx, spouse_a_id="jacaerys", spouse_b_id="baela", source_event=event)
        tx.commit()

    with Session(with_corlys) as session:
        tx = SqlAlchemyWorldTransaction(session)
        with pytest.raises(PreconditionError, match="already married"):
            execute_command(_offer(marriage_offered=True), MakeDiplomaticOfferHandler(), tx)


def test_accepted_hostage_offer_relocates_and_marks_custody(with_corlys) -> None:
    _seed_favorable_relationship(with_corlys)
    with Session(with_corlys) as session:
        session.add(
            CharacterRow(
                id="joffrey", name="Joffrey Velaryon", sex="male", birth_year=117,
                house_id="house_targaryen",
            )
        )
        session.flush()
        session.add(
            CharacterStateRow(
                character_id="joffrey", alive=True, location_id="dragonstone", health=0.9
            )
        )
        session.commit()

    with Session(with_corlys) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result = execute_command(
            _offer(hostage_offered="joffrey"), MakeDiplomaticOfferHandler(), tx
        )
        assert result.status == "success"

    with Session(with_corlys) as session:
        state = session.get(CharacterStateRow, "joffrey")
        assert state.held_by_house_id == "house_velaryon"
        assert state.location_id == "dragonstone"  # corlys's own location


def test_accepted_military_pledge_creates_an_obligation(with_corlys) -> None:
    _seed_favorable_relationship(with_corlys)

    with Session(with_corlys) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result = execute_command(
            _offer(military_support_pledged=True), MakeDiplomaticOfferHandler(), tx
        )
        assert result.status == "success"

    with Session(with_corlys) as session:
        tx = SqlAlchemyWorldTransaction(session)
        jace_to_corlys = get_relationship(tx, "jacaerys", "corlys")
        assert jace_to_corlys.obligation > 0.0


def test_accepted_prisoner_release_clears_custody(with_corlys) -> None:
    _seed_favorable_relationship(with_corlys)
    with Session(with_corlys) as session:
        state = session.get(CharacterStateRow, "corlys")
        state.held_by_house_id = "house_targaryen"
        session.commit()

    with Session(with_corlys) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result = execute_command(
            _offer(prisoner_released="corlys"), MakeDiplomaticOfferHandler(), tx
        )
        assert result.status == "success"

    with Session(with_corlys) as session:
        state = session.get(CharacterStateRow, "corlys")
        assert state.held_by_house_id is None


def test_prisoner_release_is_rejected_if_senders_house_does_not_hold_them(with_corlys) -> None:
    _seed_favorable_relationship(with_corlys)

    with Session(with_corlys) as session:
        tx = SqlAlchemyWorldTransaction(session)
        with pytest.raises(PreconditionError, match="does not hold"):
            execute_command(
                _offer(prisoner_released="corlys"), MakeDiplomaticOfferHandler(), tx
            )
