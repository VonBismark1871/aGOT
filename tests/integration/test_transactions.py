"""Implementation Spec 002's flagship test — "failed command leaves DB
unchanged" — plus the invariant checker and idempotency guarantees that
back it.
"""

from __future__ import annotations

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from westeros_sim.application.commands.base import (
    Command,
    CommandHandler,
    CommandResult,
    execute_command,
)
from westeros_sim.domain.errors import DuplicateCommandError, InvariantViolationError
from westeros_sim.domain.events import Event
from westeros_sim.domain.time import GameDate
from westeros_sim.persistence.models.campaign import CampaignRow
from westeros_sim.persistence.models.characters import CharacterStateRow
from westeros_sim.persistence.models.command_log import CommandLogRow
from westeros_sim.persistence.models.events import EventRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction


class _MoveHandler(CommandHandler[Command]):
    """Moves the actor's `location_id` to `payload["destination"]` and
    records a travel event. A minimal stand-in for the real `Travel`
    command handler that Implementation Spec 006 adds."""

    def handle(self, command: Command, tx: SqlAlchemyWorldTransaction) -> CommandResult:
        session: Session = tx._session  # test-only reach-through
        state = session.get(CharacterStateRow, command.actor_id)
        assert state is not None
        state.location_id = command.payload["destination"]
        tx.append_event(
            Event(
                id=f"evt_{command.command_id}",
                type="travel",
                occurred_on=GameDate(year=130, moon=1, day=6),
                actor_ids=(command.actor_id,),
                location_id=command.payload["destination"],
            )
        )
        return CommandResult(status="success")


class _StrandingHandler(CommandHandler[Command]):
    """Moves the actor off the map (no location) and then blows up —
    exercises both the invariant checker and the rollback contract."""

    def handle(self, command: Command, tx: SqlAlchemyWorldTransaction) -> CommandResult:
        session: Session = tx._session
        state = session.get(CharacterStateRow, command.actor_id)
        assert state is not None
        state.location_id = None
        tx.append_event(
            Event(
                id=f"evt_{command.command_id}",
                type="travel",
                occurred_on=GameDate(year=130, moon=1, day=6),
                actor_ids=(command.actor_id,),
            )
        )
        return CommandResult(status="success")


def _travel_command(**overrides) -> Command:
    payload = {
        "command_id": "cmd_travel_1",
        "type": "travel",
        "actor_id": "jacaerys",
        "idempotency_key": "idem_travel_1",
        "payload": {"destination": "driftmark"},
    }
    payload.update(overrides)
    return Command(**payload)


def test_bootstrap_creates_single_campaign_row(engine) -> None:
    with Session(engine) as session:
        campaign = session.execute(select(CampaignRow)).scalar_one()
        assert campaign.world_revision == 0
        assert (campaign.clock_year, campaign.clock_moon, campaign.clock_day) == (130, 1, 6)
        assert campaign.scenario_id == "gullet_jace_survives"


def test_successful_command_commits_event_and_advances_revision(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result = execute_command(_travel_command(), _MoveHandler(), tx)
        assert result.status == "success"
        assert result.world_revision == 1

    with Session(seeded_engine) as session:
        campaign = session.execute(select(CampaignRow)).scalar_one()
        assert campaign.world_revision == 1

        state = session.get(CharacterStateRow, "jacaerys")
        assert state.location_id == "driftmark"

        events = session.execute(select(EventRow)).scalars().all()
        assert len(events) == 1
        assert events[0].type == "travel"

        logged = session.execute(select(CommandLogRow)).scalars().all()
        assert len(logged) == 1
        assert logged[0].idempotency_key == "idem_travel_1"


def test_failed_command_leaves_db_unchanged(seeded_engine) -> None:
    class _ExplodingHandler(CommandHandler[Command]):
        def handle(self, command: Command, tx: SqlAlchemyWorldTransaction) -> CommandResult:
            session: Session = tx._session
            state = session.get(CharacterStateRow, command.actor_id)
            state.location_id = "driftmark"
            tx.append_event(
                Event(
                    id="evt_doomed",
                    type="travel",
                    occurred_on=GameDate(year=130, moon=1, day=6),
                    actor_ids=(command.actor_id,),
                )
            )
            raise RuntimeError("simulated precondition failure mid-handler")

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        with pytest.raises(RuntimeError):
            execute_command(_travel_command(), _ExplodingHandler(), tx)

    with Session(seeded_engine) as session:
        campaign = session.execute(select(CampaignRow)).scalar_one()
        assert campaign.world_revision == 0

        state = session.get(CharacterStateRow, "jacaerys")
        assert state.location_id == "dragonstone"

        assert session.execute(select(EventRow)).scalars().all() == []
        assert session.execute(select(CommandLogRow)).scalars().all() == []


def test_invariant_violation_rolls_back_and_raises(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        with pytest.raises(InvariantViolationError, match="alive but has no location"):
            execute_command(_travel_command(), _StrandingHandler(), tx)

    with Session(seeded_engine) as session:
        campaign = session.execute(select(CampaignRow)).scalar_one()
        assert campaign.world_revision == 0

        state = session.get(CharacterStateRow, "jacaerys")
        assert state.location_id == "dragonstone"

        assert session.execute(select(EventRow)).scalars().all() == []


def test_duplicate_idempotency_key_is_rejected(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        execute_command(_travel_command(), _MoveHandler(), tx)

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        with pytest.raises(DuplicateCommandError):
            execute_command(
                _travel_command(command_id="cmd_travel_2"), _MoveHandler(), tx
            )

    with Session(seeded_engine) as session:
        campaign = session.execute(select(CampaignRow)).scalar_one()
        # only the first command's commit landed
        assert campaign.world_revision == 1
        assert len(session.execute(select(CommandLogRow)).scalars().all()) == 1


def test_expected_revision_conflict_is_detected_against_real_db(seeded_engine) -> None:
    from westeros_sim.domain.errors import RevisionConflictError

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        with pytest.raises(RevisionConflictError):
            execute_command(
                _travel_command(expected_revision=41), _MoveHandler(), tx
            )
