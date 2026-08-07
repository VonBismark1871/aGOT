"""The `start_spy_mission` command (docs/architecture.md §38, §40,
Implementation Spec 019).

Only 5 of §38's 7 objectives are accepted (`domain.espionage.model.
SUPPORTED_OBJECTIVES`) — `intercept_letters` and `recruit_agent` raise
`PreconditionError` rather than silently doing nothing, since there's no
correspondence system or persistent agent-network concept to back them.
"""

from __future__ import annotations

from westeros_sim.application.commands.base import Command, CommandHandler, CommandResult
from westeros_sim.application.services.espionage import start_spy_mission
from westeros_sim.persistence.clock import SqlAlchemyWorldClock
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction
from westeros_sim.simulation.espionage import schedule_next_mission_tick


class StartSpyMissionHandler(CommandHandler[Command]):
    """`payload`: `{"mission_id": str, "agent_id": str, "objective": str,
    "target_id": str, "rumor_subject_id": str | None,
    "rumor_predicate": str | None, "rumor_value": bool | None}`. The
    sponsor is `command.actor_id`."""

    def handle(self, command: Command, tx: SqlAlchemyWorldTransaction) -> CommandResult:
        mission_id = command.payload["mission_id"]
        event = start_spy_mission(
            tx,
            mission_id=mission_id,
            sponsor_id=command.actor_id,
            agent_id=command.payload["agent_id"],
            objective=command.payload["objective"],
            target_id=command.payload["target_id"],
            rumor_subject_id=command.payload.get("rumor_subject_id"),
            rumor_predicate=command.payload.get("rumor_predicate"),
            rumor_value=command.payload.get("rumor_value"),
        )
        tx.append_event(event)

        clock = SqlAlchemyWorldClock(tx.session)
        schedule_next_mission_tick(tx.session, after=clock.current_date, mission_id=mission_id)

        return CommandResult(
            status="success",
            observations=(
                f"{command.payload['agent_id']} sets out on a mission for {command.actor_id}.",
            ),
            created_events=(event,),
        )
