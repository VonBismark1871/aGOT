"""The `travel` command (docs/architecture.md §26, §40, Implementation
Spec 006).

Starts a travel `Activity` and schedules its arrival — it does not move
the actor immediately. Arrival happens when `advance_time` processes the
scheduled `"travel_arrival"` event, same as any other command whose
effects unfold over multiple days (§78's `speak_to` example, generalized
to travel). The actual precondition-checking and bookkeeping is
`application.services.movement.start_travel`, shared with the autonomous
strategic tick (Spec 014) so NPCs travel by exactly the same rules.
"""

from __future__ import annotations

from westeros_sim.application.commands.base import Command, CommandHandler, CommandResult
from westeros_sim.application.services.movement import start_travel
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction


class TravelHandler(CommandHandler[Command]):
    """`payload`: `{"destination_id": str, "mode": str | None}`."""

    def handle(self, command: Command, tx: SqlAlchemyWorldTransaction) -> CommandResult:
        destination_id = command.payload["destination_id"]
        mode = command.payload.get("mode")

        event = start_travel(
            tx, actor_id=command.actor_id, destination_id=destination_id, mode=mode
        )
        arrival = event.payload["expected_arrival"]
        tx.append_event(event)

        return CommandResult(
            status="success",
            observations=(
                f"{command.actor_id} sets out for {destination_id}, expected to arrive "
                f"{arrival['year']}-{arrival['moon']:02d}-{arrival['day']:02d}.",
            ),
        )
