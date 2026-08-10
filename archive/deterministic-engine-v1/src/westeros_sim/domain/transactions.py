"""The `WorldTransaction` port (docs/architecture.md §5-§7, §43).

Every state-changing command runs inside exactly one `WorldTransaction`:
it reads the current `world_revision`, appends whatever events the command
produces, and either commits (advancing the revision by one) or rolls
back — never a partial write (CLAUDE.md rule 5-6). The concrete adapter
backed by SQLite/SQLAlchemy is implemented in `persistence` starting with
Implementation Spec 002; this module only fixes the contract so
`application/commands` can depend on it without depending on persistence.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Mapping
from types import TracebackType
from typing import Any, Protocol, runtime_checkable

from westeros_sim.domain.events import Event


@runtime_checkable
class CommandEnvelope(Protocol):
    """The subset of `application.commands.base.Command` the persistence
    layer needs to write a `command_log` row.

    Defined structurally (as a `Protocol`) rather than imported, so that
    `domain` never depends on `application` (CLAUDE.md "Layering") even
    though `Command` happens to satisfy this shape.
    """

    command_id: str
    type: str
    actor_id: str
    idempotency_key: str
    expected_revision: int | None
    payload: Mapping[str, Any]


class WorldTransaction(ABC):
    """A single atomic unit of world mutation."""

    @property
    @abstractmethod
    def world_revision(self) -> int:
        """The world revision this transaction is reading against. Stays
        fixed for the lifetime of the transaction; committing produces
        `world_revision + 1`."""

    @abstractmethod
    def append_event(self, event: Event) -> None:
        """Queue an event to be persisted atomically with this
        transaction's other writes on commit."""

    @abstractmethod
    def record_command(self, command: CommandEnvelope) -> None:
        """Queue a `command_log` entry for this transaction's command
        (docs/architecture.md §6, §42). Must raise
        `domain.errors.DuplicateCommandError` if `command.idempotency_key`
        has already been committed."""

    @abstractmethod
    def commit(self) -> int:
        """Persist all queued writes and return the new world_revision."""

    @abstractmethod
    def rollback(self) -> None:
        """Discard all queued writes. Safe to call more than once."""

    def __enter__(self) -> WorldTransaction:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        if exc is not None:
            self.rollback()
