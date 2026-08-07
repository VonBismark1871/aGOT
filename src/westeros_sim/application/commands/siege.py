"""The `start_siege` command (docs/architecture.md §34-§36, §40,
Implementation Spec 022).

This — not writing `controlling_house_id` directly — is what the player
calls. Whether the siege actually captures the location is decided tick
by tick by `simulation.siege.run_siege_tick`, dispatched from
`advance_time`; this command only starts the siege against an army
already stationed at a hostile-held location with the field clear of
enemy armies (`engage_battle` first, if there's a garrison to fight).
"""

from __future__ import annotations

from westeros_sim.application.commands.base import Command, CommandHandler, CommandResult
from westeros_sim.application.services.siege import start_siege
from westeros_sim.persistence.clock import SqlAlchemyWorldClock
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction
from westeros_sim.simulation.siege import schedule_next_siege_tick


class StartSiegeHandler(CommandHandler[Command]):
    """`payload`: `{"siege_id": str, "army_id": str}`. The location
    besieged is wherever `army_id` currently stands."""

    def handle(self, command: Command, tx: SqlAlchemyWorldTransaction) -> CommandResult:
        siege_id = command.payload["siege_id"]
        event = start_siege(tx, siege_id=siege_id, army_id=command.payload["army_id"])
        tx.append_event(event)

        clock = SqlAlchemyWorldClock(tx.session)
        schedule_next_siege_tick(tx.session, after=clock.current_date, siege_id=siege_id)

        return CommandResult(
            status="success",
            observations=(
                f"{event.payload['army_id']} settles in to besiege {event.location_id}.",
            ),
            created_events=(event,),
        )
