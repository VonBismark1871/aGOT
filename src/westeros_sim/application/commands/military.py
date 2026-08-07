"""The `raise_army`, `move_army`, and `engage_battle` commands
(docs/architecture.md §34-§36, §40, Implementation Spec 016; commander
capture added Spec 023).

`raise_army`/`move_army` delegate their bookkeeping to
`application.services.military`, same split `travel`/`make_diplomatic_
offer` use. `engage_battle` is the one command that draws from
`SimulationRNG`'s `"battle"` stream (§8) — one roll for the fight itself,
one more per participating dragon for wound risk, and one more for
whether the losing side's routed commander is captured — and hands the
rolls to `resolve_battle_between_armies`, which applies the deterministic
domain formulas. Claude never picks a winner (§35).
"""

from __future__ import annotations

from westeros_sim.application.commands.base import Command, CommandHandler, CommandResult
from westeros_sim.application.services.military import (
    raise_army,
    resolve_battle_between_armies,
    start_army_movement,
)
from westeros_sim.domain.military.model import ArmyComposition
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction
from westeros_sim.simulation.rng import SimulationRNG

__all__ = ["EngageBattleHandler", "MoveArmyHandler", "RaiseArmyHandler"]


class RaiseArmyHandler(CommandHandler[Command]):
    """`payload`: `{"army_id": str, "owner_house_id": str,
    "commander_character_id": str | None, "location_id": str,
    "composition": {troop_type: int, ...}}`."""

    def handle(self, command: Command, tx: SqlAlchemyWorldTransaction) -> CommandResult:
        composition = ArmyComposition.model_validate(command.payload.get("composition", {}))
        event = raise_army(
            tx,
            army_id=command.payload["army_id"],
            owner_house_id=command.payload["owner_house_id"],
            commander_character_id=command.payload.get("commander_character_id"),
            location_id=command.payload["location_id"],
            composition=composition,
        )
        tx.append_event(event)
        return CommandResult(
            status="success",
            observations=(
                f"{event.payload['army_id']} is raised at {event.location_id} "
                f"with {composition.total_manpower()} soldiers.",
            ),
            created_events=(event,),
        )


class MoveArmyHandler(CommandHandler[Command]):
    """`payload`: `{"army_id": str, "destination_id": str}`."""

    def handle(self, command: Command, tx: SqlAlchemyWorldTransaction) -> CommandResult:
        event = start_army_movement(
            tx,
            army_id=command.payload["army_id"],
            destination_id=command.payload["destination_id"],
        )
        arrival = event.payload["expected_arrival"]
        tx.append_event(event)
        return CommandResult(
            status="success",
            observations=(
                f"{event.payload['army_id']} marches for {event.payload['destination_id']}, "
                f"expected to arrive {arrival['year']}-{arrival['moon']:02d}-{arrival['day']:02d}.",
            ),
            created_events=(event,),
        )


class EngageBattleHandler(CommandHandler[Command]):
    """`payload`: `{"attacker_army_id": str, "defender_army_id": str,
    "attacker_dragon_id": str | None, "defender_dragon_id": str | None}`.
    The attacker is whichever army the command names first — a player
    ordering their own army to attack always names it as the attacker."""

    def handle(self, command: Command, tx: SqlAlchemyWorldTransaction) -> CommandResult:
        attacker_dragon_id = command.payload.get("attacker_dragon_id")
        defender_dragon_id = command.payload.get("defender_dragon_id")

        rng = SimulationRNG(tx.campaign_seed)
        stream = rng.open_stream("battle", world_revision=tx.world_revision)
        battle_random_roll = stream.uniform(-0.15, 0.15)
        dragon_wound_rolls = {
            dragon_id: stream.uniform(0.0, 1.0)
            for dragon_id in (attacker_dragon_id, defender_dragon_id)
            if dragon_id is not None
        }
        commander_capture_roll = stream.uniform(0.0, 1.0)

        result, events = resolve_battle_between_armies(
            tx,
            attacker_army_id=command.payload["attacker_army_id"],
            defender_army_id=command.payload["defender_army_id"],
            attacker_dragon_id=attacker_dragon_id,
            defender_dragon_id=defender_dragon_id,
            battle_random_roll=battle_random_roll,
            dragon_wound_rolls=dragon_wound_rolls,
            commander_capture_roll=commander_capture_roll,
        )
        for event in events:
            tx.append_event(event)

        battle_event = events[0]
        rout_note = " The loser breaks and routs." if result.loser_routed else ""
        observations = [
            f"{battle_event.payload[f'{result.winner}_army_id']} wins the battle at "
            f"{battle_event.location_id}.{rout_note}"
        ]
        if len(events) > 1:
            capture_event = events[1]
            observations.append(f"{capture_event.payload['commander_id']} is captured.")

        return CommandResult(
            status="success",
            observations=tuple(observations),
            created_events=events,
        )
