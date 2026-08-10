"""Implementation Spec 020: the strategic tick's three new goal types —
`improve_relationship`, `eliminate_rival`, `raise_army` — route through
exactly the same commands/services a player would use, with zero player
input, the same "world keeps moving" property §86 already established
for `be_at`."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from westeros_sim.application.commands.advance_time import AdvanceTimeHandler
from westeros_sim.application.commands.base import Command, execute_command
from westeros_sim.application.services.relationships import (
    apply_relationship_change,
    get_relationship,
)
from westeros_sim.domain.events import Event
from westeros_sim.domain.time import GameDate
from westeros_sim.persistence.models.characters import CharacterRow, CharacterStateRow
from westeros_sim.persistence.models.goals import GoalRow
from westeros_sim.persistence.models.intrigue import PlotRow
from westeros_sim.persistence.models.military import ArmyRow
from westeros_sim.persistence.models.scheduled_events import ScheduledEventRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction
from westeros_sim.simulation.ticks import schedule_next_strategic_tick


def _advance(days: int) -> Command:
    return Command(
        command_id=f"cmd_advance_{days}",
        type="advance_time",
        actor_id="jacaerys",
        idempotency_key=f"idem_advance_{days}",
        payload={"days": days},
    )


def _add_character(engine, character_id: str, *, house_id: str | None = None) -> None:
    with Session(engine) as session:
        session.add(
            CharacterRow(
                id=character_id, name=character_id, sex="female", birth_year=100,
                house_id=house_id,
            )
        )
        session.flush()
        session.add(
            CharacterStateRow(
                character_id=character_id, alive=True, location_id="dragonstone", health=0.8
            )
        )
        session.commit()


def test_npc_extends_a_goodwill_offer_and_improves_relationship(seeded_engine) -> None:
    _add_character(seeded_engine, "corlys")

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        seed_event = Event(
            id="evt_seed", type="meeting", occurred_on=GameDate(year=130, moon=1, day=6),
            actor_ids=("corlys", "jacaerys"),
        )
        tx.append_event(seed_event)
        # trust+respect high enough that even the worst roll (-10) still
        # clears the 50-point acceptance threshold with a recognition-only offer
        apply_relationship_change(
            tx, source_event=seed_event, subject_id="jacaerys", object_id="corlys",
            dimension="trust", delta=25.0, reason="setup",
        )
        apply_relationship_change(
            tx, source_event=seed_event, subject_id="jacaerys", object_id="corlys",
            dimension="respect", delta=20.0, reason="setup",
        )
        session.add(
            GoalRow(
                id="goal_corlys_befriend_jace", character_id="corlys", type="improve_relationship",
                target_id="jacaerys", priority=0.8, utility=0.8,
            )
        )
        session.flush()
        schedule_next_strategic_tick(
            session, after=GameDate(year=130, moon=1, day=6), character_ids=["corlys"]
        )
        tx.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result = execute_command(_advance(3), AdvanceTimeHandler(), tx)
        assert result.status == "success"

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        relationship = get_relationship(tx, "jacaerys", "corlys")
        assert relationship.trust > 25.0  # the goodwill offer landed


def test_npc_sponsors_a_plot_against_a_declared_rival(seeded_engine) -> None:
    _add_character(seeded_engine, "aemond")

    with Session(seeded_engine) as session:
        session.add(
            GoalRow(
                id="goal_aemond_eliminate_jace", character_id="aemond", type="eliminate_rival",
                target_id="jacaerys", priority=0.9, utility=0.9,
            )
        )
        session.flush()
        schedule_next_strategic_tick(
            session, after=GameDate(year=130, moon=1, day=6), character_ids=["aemond"]
        )
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result = execute_command(_advance(3), AdvanceTimeHandler(), tx)
        assert result.status == "success"

    with Session(seeded_engine) as session:
        [plot] = session.execute(select(PlotRow)).scalars().all()
        assert plot.sponsor_id == "aemond"
        assert plot.target_id == "jacaerys"
        assert plot.status == "active"

        [scheduled] = session.execute(
            select(ScheduledEventRow).where(ScheduledEventRow.type == "plot_tick")
        ).scalars().all()
        assert scheduled.status == "pending"


def test_npc_does_not_stack_a_second_plot_against_the_same_rival(seeded_engine) -> None:
    _add_character(seeded_engine, "aemond")

    with Session(seeded_engine) as session:
        session.add(
            GoalRow(
                id="goal_aemond_eliminate_jace", character_id="aemond", type="eliminate_rival",
                target_id="jacaerys", priority=0.9, utility=0.9,
            )
        )
        session.flush()
        schedule_next_strategic_tick(
            session, after=GameDate(year=130, moon=1, day=6), character_ids=["aemond"]
        )
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        # 3 days: first tick fires and sponsors a plot; 3 more: second
        # tick fires but a plot against jacaerys is already active
        execute_command(_advance(7), AdvanceTimeHandler(), tx)

    with Session(seeded_engine) as session:
        plots = session.execute(select(PlotRow)).scalars().all()
        assert len(plots) == 1


def test_npc_raises_a_home_guard_army(seeded_engine) -> None:
    _add_character(seeded_engine, "corlys", house_id="house_velaryon")

    with Session(seeded_engine) as session:
        session.add(
            GoalRow(
                id="goal_corlys_raise_army", character_id="corlys", type="raise_army",
                priority=0.7, utility=0.7,
            )
        )
        session.flush()
        schedule_next_strategic_tick(
            session, after=GameDate(year=130, moon=1, day=6), character_ids=["corlys"]
        )
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result = execute_command(_advance(3), AdvanceTimeHandler(), tx)
        assert result.status == "success"

    with Session(seeded_engine) as session:
        [army] = session.execute(select(ArmyRow)).scalars().all()
        assert army.owner_house_id == "house_velaryon"
        assert army.commander_character_id == "corlys"
        assert army.levies > 0


def test_npc_does_not_raise_a_second_army_once_house_has_one(seeded_engine) -> None:
    _add_character(seeded_engine, "corlys", house_id="house_velaryon")

    with Session(seeded_engine) as session:
        session.add(
            GoalRow(
                id="goal_corlys_raise_army", character_id="corlys", type="raise_army",
                priority=0.7, utility=0.7,
            )
        )
        session.flush()
        schedule_next_strategic_tick(
            session, after=GameDate(year=130, moon=1, day=6), character_ids=["corlys"]
        )
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        # first tick raises the army; a later tick (goal stays "active",
        # priority unchanged) must not raise a second one
        execute_command(_advance(7), AdvanceTimeHandler(), tx)

    with Session(seeded_engine) as session:
        armies = session.execute(select(ArmyRow)).scalars().all()
        assert len(armies) == 1
