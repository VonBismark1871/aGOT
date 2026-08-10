"""Command envelope, handler contract, and result contract
(docs/architecture.md §42-§44).

`execute_command` implements the outer shell of the command pipeline
(§43): revision check, handler dispatch, commit-or-rollback. It
deliberately does *not* implement entity resolution, authority checks,
knowledge checks, or rule resolution — those are concerns of each concrete
`CommandHandler`, added per bounded context starting with Implementation
Spec 002.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Mapping, Sequence
from typing import Any, Literal

import pydantic

from westeros_sim.domain.errors import RevisionConflictError
from westeros_sim.domain.events import Event
from westeros_sim.domain.transactions import WorldTransaction


class Command(pydantic.BaseModel):
    """A player- or NPC-issued instruction to change world state.

    This is what an MCP tool call becomes before it reaches the
    application layer. Claude never fills in anything beyond `type`,
    `actor_id`, and `payload` — `command_id` and `idempotency_key` are
    assigned by the MCP adapter, not by the model.
    """

    model_config = pydantic.ConfigDict(frozen=True)

    command_id: str
    type: str
    actor_id: str
    idempotency_key: str
    expected_revision: int | None = None
    payload: Mapping[str, Any] = pydantic.Field(default_factory=dict)


CommandStatus = Literal["success", "partial_success", "failure"]


class CommandResult(pydantic.BaseModel):
    """What a command handler hands back to the caller (docs/architecture.md
    §44). This — and nothing else — is what narration may be built from.
    """

    model_config = pydantic.ConfigDict(frozen=True)

    status: CommandStatus
    elapsed_days: int = 0
    observations: Sequence[str] = ()
    npc_utterances: Sequence[Mapping[str, Any]] = ()
    known_new_facts: Sequence[str] = ()
    costs: Mapping[str, Any] = pydantic.Field(default_factory=dict)
    created_events: Sequence[Event] = ()
    interruptions: Sequence[str] = ()
    world_revision: int = 0
    """Filled in by `execute_command` after commit — handlers should leave
    this at the default; the pre-commit value isn't known yet."""


class CommandHandler[TCommand: Command](ABC):
    """Validates preconditions, resolves rules, mutates state through the
    given transaction, and returns a `CommandResult`.

    Implementations live in `application/commands/<context>/` next to the
    domain rules they orchestrate (CLAUDE.md "Layering"), not inside
    `mcp/`.
    """

    @abstractmethod
    def handle(self, command: TCommand, tx: WorldTransaction) -> CommandResult: ...


def execute_command[TCommand: Command](
    command: TCommand,
    handler: CommandHandler[TCommand],
    tx: WorldTransaction,
) -> CommandResult:
    """Run the transactional shell of the command pipeline
    (docs/architecture.md §43): check the expected revision, dispatch to
    the handler, commit on success, roll back on any exception.
    """
    if (
        command.expected_revision is not None
        and command.expected_revision != tx.world_revision
    ):
        raise RevisionConflictError(command.expected_revision, tx.world_revision)

    try:
        result = handler.handle(command, tx)
        tx.record_command(command)
    except Exception:
        tx.rollback()
        raise

    new_revision = tx.commit()
    return result.model_copy(update={"world_revision": new_revision})
