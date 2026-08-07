"""An in-memory `WorldTransaction` used only by tests to exercise the
command pipeline contract without a real database. The concrete
SQLite-backed adapter is Implementation Spec 002.
"""

from __future__ import annotations

from westeros_sim.domain.events import Event
from westeros_sim.domain.transactions import WorldTransaction


class InMemoryWorldTransaction(WorldTransaction):
    def __init__(self, world_revision: int) -> None:
        self._revision = world_revision
        self._pending_events: list[Event] = []
        self.committed = False
        self.rolled_back = False

    @property
    def world_revision(self) -> int:
        return self._revision

    def append_event(self, event: Event) -> None:
        if self.committed or self.rolled_back:
            raise RuntimeError("transaction already finalized")
        self._pending_events.append(event)

    def commit(self) -> int:
        if self.rolled_back:
            raise RuntimeError("cannot commit a rolled-back transaction")
        self.committed = True
        self._revision += 1
        return self._revision

    def rollback(self) -> None:
        self.rolled_back = True
        self._pending_events.clear()
