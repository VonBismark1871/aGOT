"""Implementation Spec 014's Definition of Done (§86): if the player does
nothing for a month, the world still changes. Addam of Hull has a
"be_at dragonstone" goal and a real two-hop route to get there; the
strategic tick is what actually moves him, with no command from the
player at all beyond letting time pass.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from westeros_sim.application.commands.advance_time import AdvanceTimeHandler
from westeros_sim.application.commands.base import Command, execute_command
from westeros_sim.domain.time import GameDate
from westeros_sim.persistence.models.characters import CharacterRow, CharacterStateRow
from westeros_sim.persistence.models.goals import GoalRow
from westeros_sim.persistence.models.locations import LocationRow
from westeros_sim.persistence.models.routes import RouteRow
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


def _with_addam_goal(engine):
    """seeded_engine plus Hull, a hull->driftmark route, Addam of Hull at
    Hull, and his goal to reach Dragonstone (where seeded_engine already
    places jacaerys and the dragonstone<->driftmark route)."""
    with Session(engine) as session:
        session.add(LocationRow(id="hull", name="Hull", type="town"))
        session.add(
            CharacterRow(id="addam_of_hull", name="Addam of Hull", sex="male", birth_year=112)
        )
        session.flush()
        session.add(
            CharacterStateRow(
                character_id="addam_of_hull", alive=True, location_id="hull", health=0.8
            )
        )
        session.add(
            RouteRow(
                id="driftmark_hull",
                from_location_id="driftmark",
                to_location_id="hull",
                modes=["horse"],
                distance=10,
                travel_days={"horse": 1},
            )
        )
        session.add(
            GoalRow(
                id="goal_addam_reach_dragonstone",
                character_id="addam_of_hull",
                type="be_at",
                target_id="dragonstone",
                priority=0.7,
                utility=0.6,
            )
        )
        session.flush()
        schedule_next_strategic_tick(
            session, after=GameDate(year=130, moon=1, day=6), character_ids=["addam_of_hull"]
        )
        session.commit()
    return engine


def test_npc_starts_traveling_toward_their_goal_without_any_player_command(
    seeded_engine,
) -> None:
    engine = _with_addam_goal(seeded_engine)

    with Session(engine) as session:
        state = session.get(CharacterStateRow, "addam_of_hull")
        assert state.location_id == "hull"
        assert state.current_activity is None

    with Session(engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        # the tick is scheduled 3 days out; advancing 3 days should fire it
        execute_command(_advance(3), AdvanceTimeHandler(), tx)

    with Session(engine) as session:
        state = session.get(CharacterStateRow, "addam_of_hull")
        assert state.current_activity is not None  # now traveling
        assert state.location_id == "hull"  # not arrived yet


def test_npc_eventually_arrives_and_tick_reschedules_itself(seeded_engine) -> None:
    engine = _with_addam_goal(seeded_engine)

    with Session(engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        # 3 days: tick fires, Addam departs (hull->driftmark->dragonstone,
        # 2 legs by horse ~ 2 days). A generous 10-day window covers both
        # the tick firing and the whole journey completing.
        execute_command(_advance(10), AdvanceTimeHandler(), tx)

    with Session(engine) as session:
        state = session.get(CharacterStateRow, "addam_of_hull")
        assert state.location_id == "dragonstone"
        assert state.current_activity is None

        ticks = session.execute(
            select(ScheduledEventRow).where(ScheduledEventRow.type == "strategic_tick")
        ).scalars().all()
        # the original tick fired; a new one must have been scheduled to
        # keep the world moving (§86) — even though Addam has nothing
        # left to do, the scheduler doesn't know that in advance
        assert any(row.status == "fired" for row in ticks)
        assert any(row.status == "pending" for row in ticks)


def test_npc_with_no_actionable_goal_does_nothing_and_tick_still_reschedules(
    seeded_engine,
) -> None:
    """Once Addam arrives, later ticks find no candidate action for him
    (he's already at his target) and correctly do nothing — not a bug."""
    engine = _with_addam_goal(seeded_engine)

    with Session(engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        execute_command(_advance(10), AdvanceTimeHandler(), tx)  # Addam arrives

    with Session(engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        # another 3+ days: the rescheduled tick fires again, finds Addam
        # already at dragonstone, and does nothing to him
        execute_command(_advance(4), AdvanceTimeHandler(), tx)

    with Session(engine) as session:
        state = session.get(CharacterStateRow, "addam_of_hull")
        assert state.location_id == "dragonstone"
        assert state.current_activity is None


def test_month_of_silence_still_changes_the_world(seeded_engine) -> None:
    """The Definition of Done, stated almost literally: advance a month
    with no other command, and Addam has moved anyway."""
    engine = _with_addam_goal(seeded_engine)

    with Session(engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result = execute_command(_advance(30), AdvanceTimeHandler(), tx)
        assert result.elapsed_days == 30

    with Session(engine) as session:
        state = session.get(CharacterStateRow, "addam_of_hull")
        assert state.location_id == "dragonstone"
