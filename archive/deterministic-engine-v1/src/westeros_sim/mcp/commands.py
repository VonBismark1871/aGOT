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
from westeros_sim.application.commands.dialogue import SpeakToHandler
from westeros_sim.application.commands.diplomacy import MakeDiplomaticOfferHandler
from westeros_sim.application.commands.espionage import StartSpyMissionHandler
from westeros_sim.application.commands.intrigue import StartAssassinationPlotHandler
from westeros_sim.application.commands.military import (
    EngageBattleHandler,
    MoveArmyHandler,
    RaiseArmyHandler,
)
from westeros_sim.application.commands.siege import StartSiegeHandler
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
    title_offered: str | None = None,
    marriage_offered: bool = False,
    betrothal_offered: bool = False,
    hostage_offered: str | None = None,
    military_support_pledged: bool = False,
    fleet_support_pledged: bool = False,
    prisoner_released: str | None = None,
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
                "title_offered": title_offered,
                "marriage_offered": marriage_offered,
                "betrothal_offered": betrothal_offered,
                "hostage_offered": hostage_offered,
                "military_support_pledged": military_support_pledged,
                "fleet_support_pledged": fleet_support_pledged,
                "prisoner_released": prisoner_released,
            },
        },
    )
    with Session(game.engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result = execute_command(command, MakeDiplomaticOfferHandler(), tx)
    return result.model_dump(mode="json")


def raise_army(
    game: GameSession,
    army_id: str,
    owner_house_id: str,
    location_id: str,
    *,
    commander_character_id: str | None = None,
    levies: int = 0,
    men_at_arms: int = 0,
    knights: int = 0,
    archers: int = 0,
    cavalry: int = 0,
    mercenaries: int = 0,
) -> dict[str, Any]:
    command = Command(
        command_id=f"cmd_{uuid.uuid4().hex}",
        type="raise_army",
        actor_id=game.player_character_id,
        idempotency_key=f"idem_{uuid.uuid4().hex}",
        payload={
            "army_id": army_id,
            "owner_house_id": owner_house_id,
            "commander_character_id": commander_character_id,
            "location_id": location_id,
            "composition": {
                "levies": levies,
                "men_at_arms": men_at_arms,
                "knights": knights,
                "archers": archers,
                "cavalry": cavalry,
                "mercenaries": mercenaries,
            },
        },
    )
    with Session(game.engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result = execute_command(command, RaiseArmyHandler(), tx)
    return result.model_dump(mode="json")


def move_army(game: GameSession, army_id: str, destination_id: str) -> dict[str, Any]:
    command = Command(
        command_id=f"cmd_{uuid.uuid4().hex}",
        type="move_army",
        actor_id=game.player_character_id,
        idempotency_key=f"idem_{uuid.uuid4().hex}",
        payload={"army_id": army_id, "destination_id": destination_id},
    )
    with Session(game.engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result = execute_command(command, MoveArmyHandler(), tx)
    return result.model_dump(mode="json")


def engage_battle(
    game: GameSession,
    attacker_army_id: str,
    defender_army_id: str,
    *,
    attacker_dragon_id: str | None = None,
    defender_dragon_id: str | None = None,
) -> dict[str, Any]:
    command = Command(
        command_id=f"cmd_{uuid.uuid4().hex}",
        type="engage_battle",
        actor_id=game.player_character_id,
        idempotency_key=f"idem_{uuid.uuid4().hex}",
        payload={
            "attacker_army_id": attacker_army_id,
            "defender_army_id": defender_army_id,
            "attacker_dragon_id": attacker_dragon_id,
            "defender_dragon_id": defender_dragon_id,
        },
    )
    with Session(game.engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result = execute_command(command, EngageBattleHandler(), tx)
    return result.model_dump(mode="json")


def start_assassination_plot(
    game: GameSession,
    plot_id: str,
    target_id: str,
    *,
    participant_ids: list[str] | None = None,
    resources: float = 0.0,
) -> dict[str, Any]:
    command = Command(
        command_id=f"cmd_{uuid.uuid4().hex}",
        type="start_assassination_plot",
        actor_id=game.player_character_id,
        idempotency_key=f"idem_{uuid.uuid4().hex}",
        payload={
            "plot_id": plot_id,
            "target_id": target_id,
            "participant_ids": participant_ids or [],
            "resources": resources,
        },
    )
    with Session(game.engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result = execute_command(command, StartAssassinationPlotHandler(), tx)
    return result.model_dump(mode="json")


def start_spy_mission(
    game: GameSession,
    mission_id: str,
    agent_id: str,
    objective: str,
    target_id: str,
    *,
    rumor_subject_id: str | None = None,
    rumor_predicate: str | None = None,
    rumor_value: bool | None = None,
) -> dict[str, Any]:
    command = Command(
        command_id=f"cmd_{uuid.uuid4().hex}",
        type="start_spy_mission",
        actor_id=game.player_character_id,
        idempotency_key=f"idem_{uuid.uuid4().hex}",
        payload={
            "mission_id": mission_id,
            "agent_id": agent_id,
            "objective": objective,
            "target_id": target_id,
            "rumor_subject_id": rumor_subject_id,
            "rumor_predicate": rumor_predicate,
            "rumor_value": rumor_value,
        },
    )
    with Session(game.engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result = execute_command(command, StartSpyMissionHandler(), tx)
    return result.model_dump(mode="json")


def start_siege(game: GameSession, siege_id: str, army_id: str) -> dict[str, Any]:
    command = Command(
        command_id=f"cmd_{uuid.uuid4().hex}",
        type="start_siege",
        actor_id=game.player_character_id,
        idempotency_key=f"idem_{uuid.uuid4().hex}",
        payload={"siege_id": siege_id, "army_id": army_id},
    )
    with Session(game.engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result = execute_command(command, StartSiegeHandler(), tx)
    return result.model_dump(mode="json")


def speak_to(game: GameSession, listener_id: str, topic: str | None = None) -> dict[str, Any]:
    command = Command(
        command_id=f"cmd_{uuid.uuid4().hex}",
        type="speak_to",
        actor_id=game.player_character_id,
        idempotency_key=f"idem_{uuid.uuid4().hex}",
        payload={"listener_id": listener_id, "topic": topic},
    )
    with Session(game.engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        result = execute_command(command, SpeakToHandler(), tx)
    return result.model_dump(mode="json")
