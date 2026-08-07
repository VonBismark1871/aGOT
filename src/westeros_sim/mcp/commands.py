"""Write MCP tools (docs/architecture.md §40-§44, §82).

Every tool here does exactly one thing: build a `Command` envelope and
run it through `execute_command`. `command_id`/`idempotency_key` are
generated server-side — Claude supplies intent (a destination, a number
of days), never the envelope's bookkeeping fields (§42). No tool here
touches SQL or a persistence model directly; that's `application/commands`'
job, reached only through `execute_command`.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from westeros_sim.application.commands.advance_time import AdvanceTimeHandler
from westeros_sim.application.commands.base import Command, execute_command
from westeros_sim.application.commands.diplomacy import MakeDiplomaticOfferHandler
from westeros_sim.application.commands.travel import TravelHandler
from westeros_sim.mcp.context import GameSession
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction


def travel(game: GameSession, destination_id: str, mode: str | None = None) -> dict[str, Any]:
    command = Command(
        command_id=f"cmd_{uuid.uuid4().hex}",
        type="travel",
        actor_id=game.player_character_id,
        idempotency_key=f"idem_{uuid.uuid4().hex}",
        payload={"destination_id": destination_id, "mode": mode},
    )
    with Session(game.engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result = execute_command(command, TravelHandler(), tx)
    return result.model_dump(mode="json")


def advance_time(
    game: GameSession,
    *,
    days: int | None = None,
    until: dict[str, int] | None = None,
    until_interruption: bool = False,
) -> dict[str, Any]:
    payload: dict[str, Any] = {}
    if days is not None:
        payload["days"] = days
    if until is not None:
        payload["until"] = until
    if until_interruption:
        payload["until_interruption"] = True

    command = Command(
        command_id=f"cmd_{uuid.uuid4().hex}",
        type="advance_time",
        actor_id=game.player_character_id,
        idempotency_key=f"idem_{uuid.uuid4().hex}",
        payload=payload,
    )
    with Session(game.engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result = execute_command(command, AdvanceTimeHandler(), tx)
    return result.model_dump(mode="json")


def make_diplomatic_offer(
    game: GameSession,
    recipient_id: str,
    *,
    recognition: bool = False,
    non_aggression: bool = False,
    gold_promised: float = 0.0,
) -> dict[str, Any]:
    command = Command(
        command_id=f"cmd_{uuid.uuid4().hex}",
        type="make_diplomatic_offer",
        actor_id=game.player_character_id,
        idempotency_key=f"idem_{uuid.uuid4().hex}",
        payload={
            "recipient_id": recipient_id,
            "terms": {
                "recognition": recognition,
                "non_aggression": non_aggression,
                "gold_promised": gold_promised,
            },
        },
    )
    with Session(game.engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result = execute_command(command, MakeDiplomaticOfferHandler(), tx)
    return result.model_dump(mode="json")
