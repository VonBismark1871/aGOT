"""Domain-level errors shared by every command handler.

These map onto the command pipeline stages in docs/architecture.md §43:
a `RevisionConflictError` is the §7 optimistic-concurrency conflict, a
`PreconditionError` is a failed precondition check, and an
`InvariantViolationError` is a failed post-commit invariant (§69-§70) that
forces a rollback.
"""

from __future__ import annotations


class WorldError(Exception):
    """Base class for all errors raised by the domain/application layers."""


class RevisionConflictError(WorldError):
    """Raised when a command's `expected_revision` no longer matches the
    world's current revision (docs/architecture.md §7)."""

    def __init__(self, expected_revision: int, actual_revision: int) -> None:
        self.expected_revision = expected_revision
        self.actual_revision = actual_revision
        super().__init__(
            f"expected revision {expected_revision}, actual {actual_revision}"
        )


class PreconditionError(WorldError):
    """Raised when a command's preconditions are not met (e.g. the actor is
    dead, the target is unreachable, the actor lacks authority)."""


class InvariantViolationError(WorldError):
    """Raised when a world invariant (docs/architecture.md §69-§70) would be
    violated by a command's mutations. Always forces a rollback."""


class DuplicateCommandError(WorldError):
    """Raised when a command's `idempotency_key` has already been committed
    (docs/architecture.md §42)."""

    def __init__(self, idempotency_key: str) -> None:
        self.idempotency_key = idempotency_key
        super().__init__(f"command already committed: {idempotency_key}")
