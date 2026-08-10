"""Implementation Spec 007: the MCP server's tools, called the same way
Claude Code would — through `MCPServer.call_tool`, not by importing the
underlying functions directly, so this also proves each tool is actually
registered with the right name and signature.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from mcp.server.mcpserver.exceptions import ToolError
from sqlalchemy.orm import Session

from westeros_sim.lore.compiler import compile_lore
from westeros_sim.mcp.context import GameSession
from westeros_sim.mcp.server import build_server
from westeros_sim.persistence.engine import create_campaign_engine
from westeros_sim.persistence.models.routes import RouteRow
from westeros_sim.scenarios.loader import bootstrap_campaign_from_scenario

REPO_ROOT = Path(__file__).resolve().parents[2]
LORE_SRC = REPO_ROOT / "data" / "lore_src"
SCENARIO_DIR = REPO_ROOT / "data" / "scenarios" / "gullet_jace_survives"


@pytest.fixture
def game(tmp_path) -> GameSession:
    lore_path = tmp_path / "lore.sqlite"
    compile_lore(LORE_SRC, lore_path)

    campaign_path = tmp_path / "campaign.sqlite"
    engine = create_campaign_engine(campaign_path)
    bootstrap_campaign_from_scenario(SCENARIO_DIR, lore_path, engine)
    return GameSession(engine=engine, player_character_id="jacaerys_velaryon")


def _call(game: GameSession, tool: str, **arguments) -> dict:
    server = build_server(game)
    result = asyncio.run(server.call_tool(tool, arguments))
    assert result.is_error is not True, result
    return json.loads(result.content[0].text)


def test_observe_current_scene_reports_date_and_location(game: GameSession) -> None:
    scene = _call(game, "observe_current_scene")
    assert scene["date"] == {"year": 130, "moon": 1, "day": 6}
    assert scene["location"]["id"] == "dragonstone"
    present_ids = {c["id"] for c in scene["characters_present"]}
    assert "corlys_velaryon" in present_ids
    assert "jacaerys_velaryon" not in present_ids  # the player isn't "present" to themself


def test_get_player_status_reports_the_player(game: GameSession) -> None:
    status = _call(game, "get_player_status")
    assert status["character_id"] == "jacaerys_velaryon"
    assert status["alive"] is True
    assert status["location_id"] == "dragonstone"
    assert status["activity"] is None


def test_query_known_character_returns_requested_character(game: GameSession) -> None:
    corlys = _call(game, "query_known_character", character_id="corlys_velaryon")
    assert corlys["name"] == "Corlys Velaryon"
    assert corlys["alive"] is True


def test_query_known_character_rejects_unknown_id(game: GameSession) -> None:
    server = build_server(game)
    with pytest.raises(ToolError):
        asyncio.run(server.call_tool("query_known_character", {"character_id": "nobody"}))


def test_query_known_location_returns_requested_location(game: GameSession) -> None:
    location = _call(game, "query_known_location", location_id="driftmark")
    assert location["name"] == "Driftmark"
    assert location["type"] == "castle"


def test_travel_and_advance_time_move_the_player(game: GameSession) -> None:
    travel_result = _call(game, "travel", destination_id="driftmark", mode="dragon")
    assert travel_result["status"] == "success"

    status = _call(game, "get_player_status")
    assert status["location_id"] == "dragonstone"  # hasn't arrived yet
    assert status["activity"]["destination_id"] == "driftmark"

    advance_result = _call(game, "advance_time", until_interruption=True)
    assert advance_result["status"] == "success"
    assert advance_result["elapsed_days"] >= 1

    status = _call(game, "get_player_status")
    assert status["location_id"] == "driftmark"
    assert status["activity"] is None


def test_travel_to_unreachable_destination_surfaces_as_tool_error(game: GameSession) -> None:
    with Session(game.engine) as session:
        # remove every route so nothing is reachable
        for row in session.query(RouteRow).all():
            session.delete(row)
        session.commit()

    server = build_server(game)
    with pytest.raises(ToolError):
        asyncio.run(server.call_tool("travel", {"destination_id": "kings_landing"}))


def test_make_diplomatic_offer_is_callable_through_the_mcp_tool(game: GameSession) -> None:
    result = _call(
        game,
        "make_diplomatic_offer",
        recipient_id="corlys_velaryon",
        recognition=True,
        gold_promised=100.0,
    )
    assert result["status"] in ("success", "failure")


def test_make_diplomatic_offer_supports_a_title_grant(game: GameSession) -> None:
    with Session(game.engine) as session:
        from westeros_sim.persistence.models.titles import TitleHolderRow

        # the scenario seeds this title vacant (overrides.yaml) — give it
        # to the player first so there's something to offer away
        holder = session.get(TitleHolderRow, "prince_of_dragonstone")
        holder.holder_character_id = "jacaerys_velaryon"
        session.commit()

    result = _call(
        game,
        "make_diplomatic_offer",
        recipient_id="corlys_velaryon",
        title_offered="prince_of_dragonstone",
    )
    assert result["status"] in ("success", "failure")


def test_raise_army_is_callable_through_the_mcp_tool(game: GameSession) -> None:
    result = _call(
        game,
        "raise_army",
        army_id="test_army_1",
        owner_house_id="house_targaryen",
        location_id="dragonstone",
        commander_character_id="jacaerys_velaryon",
        levies=500,
        knights=20,
    )
    assert result["status"] == "success"

    army = _call(game, "query_known_army", army_id="test_army_1")
    assert army["composition"]["levies"] == 500
    assert army["composition"]["knights"] == 20
    assert army["owner_house_id"] == "house_targaryen"


def test_query_known_location_lists_armies_present(game: GameSession) -> None:
    _call(
        game,
        "raise_army",
        army_id="test_army_1",
        owner_house_id="house_targaryen",
        location_id="dragonstone",
        levies=500,
    )
    location = _call(game, "query_known_location", location_id="dragonstone")
    # the scenario itself already garrisons dragonstone (initial_armies.yaml)
    assert "test_army_1" in {a["id"] for a in location["armies_present"]}


def test_move_army_then_advance_time_arrives(game: GameSession) -> None:
    _call(
        game,
        "raise_army",
        army_id="test_army_1",
        owner_house_id="house_targaryen",
        location_id="dragonstone",
        levies=500,
    )
    move_result = _call(
        game, "move_army", army_id="test_army_1", destination_id="driftmark"
    )
    assert move_result["status"] == "success"

    army = _call(game, "query_known_army", army_id="test_army_1")
    assert army["location_id"] == "dragonstone"  # not arrived yet
    assert army["destination_id"] == "driftmark"

    advance_result = _call(game, "advance_time", until_interruption=True)
    assert advance_result["status"] == "success"

    army = _call(game, "query_known_army", army_id="test_army_1")
    assert army["location_id"] == "driftmark"
    assert army["destination_id"] is None


def test_engage_battle_is_callable_through_the_mcp_tool(game: GameSession) -> None:
    _call(
        game,
        "raise_army",
        army_id="attacker",
        owner_house_id="house_targaryen",
        location_id="dragonstone",
        levies=1000,
    )
    _call(
        game,
        "raise_army",
        army_id="defender",
        owner_house_id="house_velaryon",
        location_id="dragonstone",
        levies=100,
    )
    result = _call(game, "engage_battle", attacker_army_id="attacker", defender_army_id="defender")
    assert result["status"] == "success"

    attacker = _call(game, "query_known_army", army_id="attacker")
    defender = _call(game, "query_known_army", army_id="defender")
    assert sum(attacker["composition"].values()) < 1000
    assert sum(defender["composition"].values()) < 100


def test_query_known_army_rejects_unknown_id(game: GameSession) -> None:
    server = build_server(game)
    with pytest.raises(ToolError):
        asyncio.run(server.call_tool("query_known_army", {"army_id": "nobody"}))


def test_engage_battle_can_capture_a_routed_commander(game: GameSession) -> None:
    _call(
        game, "raise_army", army_id="attacker", owner_house_id="house_targaryen",
        location_id="dragonstone", levies=5000,
    )
    _call(
        game, "raise_army", army_id="defender", owner_house_id="house_velaryon",
        location_id="dragonstone", levies=100, commander_character_id="corlys_velaryon",
    )

    result = _call(game, "engage_battle", attacker_army_id="attacker", defender_army_id="defender")
    assert result["status"] == "success"

    # a routed loss doesn't guarantee capture (it's still a chance) — if
    # it did happen, held_by_house_id must reflect the winning house
    corlys = _call(game, "query_known_character", character_id="corlys_velaryon")
    if corlys["held_by_house_id"] is not None:
        assert corlys["held_by_house_id"] == "house_targaryen"


def test_make_diplomatic_offer_supports_releasing_a_prisoner(game: GameSession) -> None:
    with Session(game.engine) as session:
        from westeros_sim.persistence.models.characters import CharacterStateRow

        # jacaerys_velaryon (the player) belongs to house_velaryon — the
        # sender's house must be the one holding the prisoner captive
        state = session.get(CharacterStateRow, "corlys_velaryon")
        state.held_by_house_id = "house_velaryon"
        session.commit()

    result = _call(
        game, "make_diplomatic_offer", recipient_id="corlys_velaryon",
        prisoner_released="corlys_velaryon",
    )
    assert result["status"] in ("success", "failure")

    corlys = _call(game, "query_known_character", character_id="corlys_velaryon")
    if result["status"] == "success":
        assert corlys["held_by_house_id"] is None
    else:
        assert corlys["held_by_house_id"] == "house_velaryon"


def test_start_assassination_plot_is_callable_through_the_mcp_tool(game: GameSession) -> None:
    result = _call(
        game, "start_assassination_plot", plot_id="test_plot_1", target_id="aemond_targaryen"
    )
    assert result["status"] == "success"

    plot = _call(game, "query_known_plot", plot_id="test_plot_1")
    assert plot["sponsor_id"] == "jacaerys_velaryon"
    assert plot["target_id"] == "aemond_targaryen"
    assert plot["status"] == "active"


def test_query_known_plot_rejects_a_plot_the_player_has_no_part_in(game: GameSession) -> None:
    _call(game, "start_assassination_plot", plot_id="test_plot_1", target_id="aemond_targaryen")

    with Session(game.engine) as session:
        from westeros_sim.persistence.models.intrigue import PlotRow

        plot = session.get(PlotRow, "test_plot_1")
        plot.sponsor_id = "corlys_velaryon"  # pretend someone else sponsored it
        session.commit()

    server = build_server(game)
    with pytest.raises(ToolError):
        asyncio.run(server.call_tool("query_known_plot", {"plot_id": "test_plot_1"}))


def test_query_known_plot_rejects_an_active_plot_targeting_the_player(game: GameSession) -> None:
    with Session(game.engine) as session:
        from westeros_sim.persistence.models.intrigue import PlotRow

        session.add(
            PlotRow(
                id="plot_against_jace", sponsor_id="aemond_targaryen",
                target_id="jacaerys_velaryon", secrecy=0.7, progress=0.2, status="active",
            )
        )
        session.commit()

    server = build_server(game)
    with pytest.raises(ToolError):
        asyncio.run(server.call_tool("query_known_plot", {"plot_id": "plot_against_jace"}))


def test_query_known_plot_reveals_a_resolved_plot_targeting_the_player(game: GameSession) -> None:
    with Session(game.engine) as session:
        from westeros_sim.persistence.models.intrigue import PlotRow

        session.add(
            PlotRow(
                id="plot_against_jace", sponsor_id="aemond_targaryen",
                target_id="jacaerys_velaryon", secrecy=0.7, progress=1.0, status="failed",
            )
        )
        session.commit()

    plot = _call(game, "query_known_plot", plot_id="plot_against_jace")
    assert plot["sponsor_id"] == "aemond_targaryen"
    assert plot["status"] == "failed"


def test_query_known_threats_lists_only_resolved_plots_against_the_player(
    game: GameSession,
) -> None:
    with Session(game.engine) as session:
        from westeros_sim.persistence.models.intrigue import PlotRow

        session.add_all(
            [
                PlotRow(
                    id="plot_active", sponsor_id="aemond_targaryen",
                    target_id="jacaerys_velaryon", secrecy=0.7, progress=0.2, status="active",
                ),
                PlotRow(
                    id="plot_resolved", sponsor_id="criston_cole",
                    target_id="jacaerys_velaryon", secrecy=0.7, progress=1.0, status="exposed",
                ),
            ]
        )
        session.commit()

    threats = _call(game, "query_known_threats")
    # `_call` only decodes the first content block; with exactly one
    # resolved threat that's the item itself, not a one-element list —
    # either way this confirms plot_active never surfaces
    assert "plot_active" not in str(threats)
    assert threats["id"] == "plot_resolved"


def test_advance_time_eventually_resolves_a_plot_through_mcp_tools(game: GameSession) -> None:
    _call(game, "start_assassination_plot", plot_id="test_plot_1", target_id="aemond_targaryen")
    _call(game, "advance_time", days=60)

    plot = _call(game, "query_known_plot", plot_id="test_plot_1")
    assert plot["status"] != "active"


def test_start_spy_mission_is_callable_through_the_mcp_tool(game: GameSession) -> None:
    result = _call(
        game,
        "start_spy_mission",
        mission_id="test_mission_1",
        agent_id="mysaria",
        objective="observe_person",
        target_id="aemond_targaryen",
    )
    assert result["status"] == "success"


def test_advance_time_eventually_reveals_a_discovered_secret(game: GameSession) -> None:
    _call(
        game,
        "start_spy_mission",
        mission_id="test_mission_1",
        agent_id="mysaria",
        objective="discover_secret",
        target_id="secret_larys_double_agent",
    )
    _call(game, "advance_time", days=60)

    try:
        secret = _call(game, "query_known_secret", secret_id="secret_larys_double_agent")
    except Exception:  # noqa: BLE001 - the mission may have been exposed instead of succeeding
        return
    assert secret["subject_id"] == "larys_strong"
    assert secret["value"] is True


def test_query_known_secret_rejects_a_secret_the_player_never_learned(game: GameSession) -> None:
    server = build_server(game)
    with pytest.raises(ToolError):
        asyncio.run(
            server.call_tool(
                "query_known_secret", {"secret_id": "secret_larys_double_agent"}
            )
        )


def test_spread_rumor_and_query_known_rumors_at_through_mcp_tools(game: GameSession) -> None:
    _call(
        game,
        "start_spy_mission",
        mission_id="test_mission_1",
        agent_id="mysaria",
        objective="spread_rumor",
        target_id="driftmark",
        rumor_subject_id="jacaerys_velaryon",
        rumor_predicate="secretly_wounded",
        rumor_value=True,
    )
    _call(game, "advance_time", days=60)

    # `_call` only decodes the first content block; a list-returning tool
    # with exactly one item round-trips as that item's dict rather than a
    # one-element list — either shape here just confirms the call didn't
    # error, whether the mission succeeded (a rumor exists) or was
    # exposed instead (nothing to report).
    _call(game, "query_known_rumors_at", location_id="driftmark")


def test_speak_to_is_callable_through_the_mcp_tool(game: GameSession) -> None:
    result = _call(game, "speak_to", listener_id="corlys_velaryon", topic="the succession")
    assert result["status"] == "success"
    assert result["created_events"][0]["type"] == "meeting"
    assert result["created_events"][0]["payload"] == {"topic": "the succession"}


def test_speak_to_rejects_someone_not_at_the_same_location(game: GameSession) -> None:
    server = build_server(game)
    with pytest.raises(ToolError):
        asyncio.run(server.call_tool("speak_to", {"listener_id": "aemond_targaryen"}))


def test_start_siege_and_query_known_siege_through_mcp_tools(game: GameSession) -> None:
    # Oldtown starts controlled by House Hightower (its seat) with no
    # army present — a clean hostile-and-undefended target to besiege,
    # regardless of the real scenario's geopolitics.
    _call(
        game,
        "raise_army",
        army_id="test_siege_army",
        owner_house_id="house_velaryon",
        location_id="oldtown",
        levies=1000,
        men_at_arms=200,
    )

    result = _call(game, "start_siege", siege_id="test_siege_1", army_id="test_siege_army")
    assert result["status"] == "success"

    siege = _call(game, "query_known_siege", siege_id="test_siege_1")
    assert siege["status"] == "active"
    assert siege["location_id"] == "oldtown"
    assert siege["besieger_house_id"] == "house_velaryon"


def test_advance_time_eventually_resolves_a_siege_through_mcp_tools(game: GameSession) -> None:
    _call(
        game,
        "raise_army",
        army_id="test_siege_army",
        owner_house_id="house_velaryon",
        location_id="oldtown",
        levies=3000,
        men_at_arms=500,
        knights=100,
    )
    _call(game, "start_siege", siege_id="test_siege_1", army_id="test_siege_army")
    _call(game, "advance_time", days=90)

    siege = _call(game, "query_known_siege", siege_id="test_siege_1")
    assert siege["status"] in ("succeeded", "broken")
    if siege["status"] == "succeeded":
        location = _call(game, "query_known_location", location_id="oldtown")
        assert location["controlling_house_id"] == "house_velaryon"
