"""The `command_log` table: every committed command
(docs/architecture.md §6, §42).

`idempotency_key` is unique so that replaying the same MCP tool call twice
(a retried call, a duplicated agent turn) cannot double-apply it — see
`domain.errors.DuplicateCommandError` and CLAUDE.md's transactionality
rule.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

from sqlalchemy import JSON
from sqlalchemy.orm import Mapped, mapped_column

from westeros_sim.persistence.models.base import Base


class CommandLogRow(Base):
    __tablename__ = "command_log"

    command_id: Mapped[str] = mapped_column(primary_key=True)
    idempotency_key: Mapped[str] = mapped_column(unique=True, index=True)
    type: Mapped[str]
    actor_id: Mapped[str]
    expected_revision: Mapped[int | None] = mapped_column(default=None)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)

    world_revision: Mapped[int]
    """The world_revision produced by committing this command."""
    issued_at: Mapped[dt.datetime]
    """Real-world (not in-game) timestamp, for debugging only."""
