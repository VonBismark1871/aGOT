"""An in-memory `WorldTransaction` used only by tests to exercise the
command pipeline contract without a real database. The concrete
SQLite-backed adapter is Implementation Spec 002
(`westeros_sim.persistence.transactions.SqlAlchemyWorldTransaction`).
"""

from __future__ import annotations

from westeros_sim.domain.errors import DuplicateCommandError
from westeros_sim.domain.events import Event
from westeros_sim.domain.transactions import CommandEnvelope, WorldTransaction


class InMemoryWorldTransaction(WorldTransaction):
    def __init__(
        self,
        world_revision: int,
        committed_idempotency_keys: set[str] | None = None,
    ) -> None:
        self._revision = world_revision
        self._pending_events: list[Event] = []
        self._pending_commands: list[CommandEnvelope] = []
        self._committed_idempotency_keys = (
            committed_idempotency_keys if committed_idempotency_keys is not None else set()
        )
        self.committed = False
        self.rolled_back = False

    @property
    def world_revision(self) -> int:
        return self._revision

    def append_event(self, event: Event) -> None:
        if self.committed or self.rolled_back:
            raise RuntimeError("transaction already finalized")
        self._pending_events.append(event)

    def record_command(self, command: CommandEnvelope) -> None:
        if self.committed or self.rolled_back:
            raise RuntimeError("transaction already finalized")
        if command.idempotency_key in self._committed_idempotency_keys:
            raise DuplicateCommandError(command.idempotency_key)
        self._pending_commands.append(command)

    def commit(self) -> int:
        if self.rolled_back:
            raise RuntimeError("cannot commit a rolled-back transaction")
        self.committed = True
        self._revision += 1
        for command in self._pending_commands:
            self._committed_idempotency_keys.add(command.idempotency_key)
        return self._revision

    def rollback(self) -> None:
        self.rolled_back = True
        self._pending_events.clear()
        self._pending_commands.clear()
