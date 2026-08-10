"""The concrete `WorldTransaction` adapter, backed by a SQLAlchemy
`Session` against `campaign.sqlite` (docs/architecture.md §5-§7, §43,
§69).

This is the only place in the codebase allowed to write to the `events`,
`command_log`, and `campaign.world_revision` columns — everything else
goes through it via the `domain.transactions.WorldTransaction` interface.
"""

from __future__ import annotations

import datetime as dt

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from westeros_sim.domain.errors import DuplicateCommandError, InvariantViolationError
from westeros_sim.domain.events import Event
from westeros_sim.domain.transactions import CommandEnvelope, WorldTransaction
from westeros_sim.persistence.invariants import check_invariants
from westeros_sim.persistence.models.campaign import CampaignRow
from westeros_sim.persistence.models.command_log import CommandLogRow
from westeros_sim.persistence.models.events import EventRow


class SqlAlchemyWorldTransaction(WorldTransaction):
    def __init__(self, session: Session) -> None:
        self._session = session
        self._campaign = session.execute(select(CampaignRow)).scalar_one()
        self._revision = self._campaign.world_revision
        self._finalized = False

    @property
    def world_revision(self) -> int:
        return self._revision

    @property
    def campaign_seed(self) -> int:
        """The campaign's RNG seed, for opening a `SimulationRNG` stream
        (§8) — every consequential roll a handler makes should be seeded
        from this, never a bare `random.random()`."""
        return self._campaign.rng_seed

    @property
    def session(self) -> Session:
        """The underlying SQLAlchemy session. Concrete command handlers
        under `application/commands/<context>/` are expected to use this
        (via `persistence.repositories` where one exists) to read and
        mutate campaign entities — only `domain/` itself must stay
        persistence-free (CLAUDE.md "Layering")."""
        return self._session

    def _require_open(self) -> None:
        if self._finalized:
            raise RuntimeError("transaction already finalized")

    def append_event(self, event: Event) -> None:
        self._require_open()
        self._session.add(
            EventRow(
                id=event.id,
                type=event.type,
                occurred_year=event.occurred_on.year,
                occurred_moon=event.occurred_on.moon,
                occurred_day=event.occurred_on.day,
                actor_ids=list(event.actor_ids),
                location_id=event.location_id,
                payload=dict(event.payload),
                world_revision=self._revision + 1,
                recorded_at=dt.datetime.now(dt.UTC),
            )
        )
        # Flushed immediately (not just added) so anything a handler adds
        # afterwards with a FOREIGN KEY on events.id — e.g. a
        # RelationshipChangeRow's event_id — satisfies that constraint
        # regardless of SQLAlchemy's otherwise-unspecified insert order
        # for unrelated mapped classes within the same flush.
        self._session.flush()

    def record_command(self, command: CommandEnvelope) -> None:
        self._require_open()
        self._session.add(
            CommandLogRow(
                command_id=command.command_id,
                idempotency_key=command.idempotency_key,
                type=command.type,
                actor_id=command.actor_id,
                expected_revision=command.expected_revision,
                payload=dict(command.payload),
                world_revision=self._revision + 1,
                issued_at=dt.datetime.now(dt.UTC),
            )
        )
        try:
            self._session.flush()
        except IntegrityError as exc:
            self._session.rollback()
            self._finalized = True
            raise DuplicateCommandError(command.idempotency_key) from exc

    def commit(self) -> int:
        self._require_open()
        self._campaign.world_revision = self._revision + 1

        violations = check_invariants(self._session)
        if violations:
            self._session.rollback()
            self._finalized = True
            raise InvariantViolationError("; ".join(violations))

        self._session.commit()
        self._finalized = True
        self._revision += 1
        return self._revision

    def rollback(self) -> None:
        if self._finalized:
            return
        self._session.rollback()
        self._finalized = True
