"""The `speak_to` command (docs/architecture.md §40, Implementation Spec
021).

The lightweight answer to "the player should be able to just talk to
someone" without inventing a chat-bot NPC or a fake persuasion
mechanic. `speak_to` only records that a conversation happened —
between whom, where, about what `topic` (a free-text label, not
interpreted by the engine at all) — so Claude has a real, structured
event to narrate specifics onto (atmosphere, personality, small talk).

It never changes relationships, knowledge, or anything else on its
own — any real outcome (a persuaded ally, new information, a broken
alliance) still has to go through `make_diplomatic_offer`,
`start_spy_mission`, or whatever system actually owns that consequence.
`speak_to` is deliberately not a backdoor around "no LLM output as
authoritative state" (CLAUDE.md rule 4): the conversation's *content* is
narration; only its bare fact — who, where, when — is a `Command`.
"""

from __future__ import annotations

import uuid

from westeros_sim.application.commands.base import Command, CommandHandler, CommandResult
from westeros_sim.domain.errors import PreconditionError
from westeros_sim.domain.events import Event
from westeros_sim.persistence.clock import SqlAlchemyWorldClock
from westeros_sim.persistence.models.characters import CharacterStateRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction


class SpeakToHandler(CommandHandler[Command]):
    """`payload`: `{"listener_id": str, "topic": str | None}`. The
    speaker is `command.actor_id`. Both must be alive and at the same
    location — a conversation isn't a raven."""

    def handle(self, command: Command, tx: SqlAlchemyWorldTransaction) -> CommandResult:
        session = tx.session
        speaker_id = command.actor_id
        listener_id = command.payload["listener_id"]
        topic = command.payload.get("topic")

        if listener_id == speaker_id:
            raise PreconditionError("cannot speak to yourself")

        speaker_state = session.get(CharacterStateRow, speaker_id)
        if speaker_state is None or not speaker_state.alive:
            raise PreconditionError(f"{speaker_id!r} cannot speak: not alive or unknown")
        listener_state = session.get(CharacterStateRow, listener_id)
        if listener_state is None or not listener_state.alive:
            raise PreconditionError(f"{listener_id!r} cannot be spoken to: not alive or unknown")
        if speaker_state.location_id != listener_state.location_id:
            raise PreconditionError(
                f"{speaker_id!r} and {listener_id!r} are not at the same location"
            )

        clock = SqlAlchemyWorldClock(session)
        event = Event(
            id=f"evt_{uuid.uuid4().hex}",
            type="meeting",
            occurred_on=clock.current_date,
            actor_ids=(speaker_id, listener_id),
            location_id=speaker_state.location_id,
            payload={"topic": topic} if topic else {},
        )
        tx.append_event(event)

        return CommandResult(
            status="success",
            observations=(f"{speaker_id} speaks with {listener_id}.",),
            created_events=(event,),
        )
