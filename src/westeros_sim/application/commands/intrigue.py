"""The `start_assassination_plot` command (docs/architecture.md §37,
§40, Implementation Spec 018).

This — not `kill_character` — is what the player calls. `resources`
(gold committed to the plot) is checked for solvency before the plot is
even created, same pattern §15's gold-promise solvency check set for
diplomacy. Whether the target actually dies is decided tick by tick by
`simulation.intrigue.run_plot_tick`, dispatched from `advance_time` —
this command only starts the plot; nothing here resolves it immediately.
"""

from __future__ import annotations

from westeros_sim.application.commands.base import Command, CommandHandler, CommandResult
from westeros_sim.application.services.intrigue import start_assassination_plot
from westeros_sim.persistence.clock import SqlAlchemyWorldClock
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction
from westeros_sim.simulation.intrigue import schedule_next_plot_tick


class StartAssassinationPlotHandler(CommandHandler[Command]):
    """`payload`: `{"plot_id": str, "target_id": str,
    "participant_ids": [str, ...], "resources": float}`. The sponsor is
    `command.actor_id`."""

    def handle(self, command: Command, tx: SqlAlchemyWorldTransaction) -> CommandResult:
        plot_id = command.payload["plot_id"]
        event = start_assassination_plot(
            tx,
            plot_id=plot_id,
            sponsor_id=command.actor_id,
            target_id=command.payload["target_id"],
            participant_ids=command.payload.get("participant_ids", ()),
            resources=command.payload.get("resources", 0.0),
        )
        tx.append_event(event)

        clock = SqlAlchemyWorldClock(tx.session)
        schedule_next_plot_tick(tx.session, after=clock.current_date, plot_id=plot_id)

        return CommandResult(
            status="success",
            observations=(
                f"A plot begins to take shape, sponsored by {command.actor_id}.",
            ),
            created_events=(event,),
        )
