import pytest

from tests.unit.fakes import InMemoryWorldTransaction
from westeros_sim.application.commands.base import (
    Command,
    CommandHandler,
    CommandResult,
    execute_command,
)
from westeros_sim.domain.errors import DuplicateCommandError, RevisionConflictError
from westeros_sim.domain.events import Event
from westeros_sim.domain.time import GameDate


class _NoopHandler(CommandHandler[Command]):
    def handle(self, command: Command, tx) -> CommandResult:  # type: ignore[override]
        tx.append_event(
            Event(
                id="evt_1",
                type="travel",
                occurred_on=GameDate(year=130, moon=1, day=6),
                actor_ids=(command.actor_id,),
            )
        )
        return CommandResult(status="success")


class _ExplodingHandler(CommandHandler[Command]):
    def handle(self, command: Command, tx) -> CommandResult:  # type: ignore[override]
        tx.append_event(
            Event(id="evt_x", type="travel", occurred_on=GameDate(year=130, moon=1, day=6))
        )
        raise RuntimeError("precondition failed after partial work")


def _command(**overrides) -> Command:
    payload = {
        "command_id": "cmd_1",
        "type": "travel",
        "actor_id": "jacaerys",
        "idempotency_key": "idem_1",
    }
    payload.update(overrides)
    return Command(**payload)


def test_command_requires_actor_and_type() -> None:
    command = _command()
    assert command.type == "travel"
    assert command.actor_id == "jacaerys"
    assert command.expected_revision is None


def test_execute_command_commits_on_success() -> None:
    tx = InMemoryWorldTransaction(world_revision=1942)
    result = execute_command(_command(expected_revision=1942), _NoopHandler(), tx)
    assert result.status == "success"
    assert tx.committed is True
    assert tx.rolled_back is False
    assert tx.world_revision == 1943
    assert result.world_revision == 1943


def test_execute_command_rejects_replayed_idempotency_key() -> None:
    seen: set[str] = set()
    tx1 = InMemoryWorldTransaction(world_revision=1, committed_idempotency_keys=seen)
    execute_command(_command(idempotency_key="idem_dupe"), _NoopHandler(), tx1)

    tx2 = InMemoryWorldTransaction(world_revision=2, committed_idempotency_keys=seen)
    with pytest.raises(DuplicateCommandError):
        execute_command(_command(idempotency_key="idem_dupe"), _NoopHandler(), tx2)
    assert tx2.rolled_back is True
    assert tx2.committed is False


def test_execute_command_rolls_back_on_handler_exception() -> None:
    tx = InMemoryWorldTransaction(world_revision=10)
    with pytest.raises(RuntimeError):
        execute_command(_command(), _ExplodingHandler(), tx)
    assert tx.rolled_back is True
    assert tx.committed is False
    # revision must not have advanced past a failed command
    assert tx.world_revision == 10


def test_execute_command_rejects_stale_revision_without_running_handler() -> None:
    tx = InMemoryWorldTransaction(world_revision=1944)
    handler = _NoopHandler()
    with pytest.raises(RevisionConflictError) as exc_info:
        execute_command(_command(expected_revision=1942), handler, tx)
    assert exc_info.value.expected_revision == 1942
    assert exc_info.value.actual_revision == 1944
    assert tx.committed is False
    assert tx.rolled_back is False


def test_execute_command_without_expected_revision_always_runs() -> None:
    tx = InMemoryWorldTransaction(world_revision=5)
    result = execute_command(_command(expected_revision=None), _NoopHandler(), tx)
    assert result.status == "success"
    assert tx.committed is True
