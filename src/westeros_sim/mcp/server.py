"""The MCP server itself (docs/architecture.md §39-§48, §82,
Implementation Spec 007).

`build_server` binds every tool to one `GameSession` via closure, so the
MCP tool signatures Claude sees never include `campaign_engine` or
`player_character_id` — those are process-level configuration, set once
by whoever launches the server (`westeros mcp serve`, Spec 008's
`scripts/play`), never per-call arguments a model could override.

This toolset is intentionally small (§39: "не давать Claude 100
инструментов"): four read-only/action tools plus `make_diplomatic_offer`
(Spec 013). More are added by later specs as their domain systems land —
`speak_to`, `issue_order`, and so on.
"""

from __future__ import annotations

from mcp.server.mcpserver import MCPServer

from westeros_sim.mcp import commands, queries
from westeros_sim.mcp.context import GameSession


def build_server(game: GameSession) -> MCPServer:
    server = MCPServer(
        name="westeros",
        instructions=(
            "Tools for playing the Westeros political simulation as its "
            "current player character. Query tools are read-only. Travel "
            "and advance_time are the only ways time or position change — "
            "there is no direct way to edit character state."
        ),
    )

    @server.tool()
    def observe_current_scene() -> dict:
        """The current in-game date, the player's location, and who else
        is there right now."""
        return queries.observe_current_scene(game)

    @server.tool()
    def get_player_status() -> dict:
        """The player character's own alive/location/health/activity."""
        return queries.get_player_status(game)

    @server.tool()
    def query_known_character(character_id: str) -> dict:
        """Look up a character by id: name, sex, alive, location, health."""
        return queries.query_known_character(game, character_id)

    @server.tool()
    def query_known_location(location_id: str) -> dict:
        """Look up a location by id: name, type, region."""
        return queries.query_known_location(game, location_id)

    @server.tool()
    def travel(destination_id: str, mode: str | None = None) -> dict:
        """Set out for another location. Starts a journey; the player
        arrives when enough time has passed — call advance_time to let it
        play out. mode (e.g. "ship", "dragon", "horse") is optional; the
        fastest available mode is used if omitted."""
        return commands.travel(game, destination_id, mode)

    @server.tool()
    def advance_time(
        days: int | None = None,
        until: dict | None = None,
        until_interruption: bool = False,
    ) -> dict:
        """Let time pass. Exactly one of: days (advance N days), until
        (a {"year", "moon", "day"} date to advance to), or
        until_interruption (advance until something happens, such as
        arriving somewhere)."""
        return commands.advance_time(
            game, days=days, until=until, until_interruption=until_interruption
        )

    @server.tool()
    def make_diplomatic_offer(
        recipient_id: str,
        recognition: bool = False,
        non_aggression: bool = False,
        gold_promised: float = 0.0,
    ) -> dict:
        """Propose terms to another character: recognition (ask them to
        recognize your claim/legitimacy), non_aggression, and/or a
        gold_promised amount you'd pay them. Whether they accept is
        decided by the simulation from their relationship toward you and
        the offer's own value — not by how persuasively you phrase it.
        Acceptance changes their trust/respect toward you and, if you
        promised gold, your obligation toward them."""
        return commands.make_diplomatic_offer(
            game,
            recipient_id,
            recognition=recognition,
            non_aggression=non_aggression,
            gold_promised=gold_promised,
        )

    return server
