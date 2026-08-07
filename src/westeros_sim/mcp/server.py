"""The MCP server itself (docs/architecture.md §39-§48, §82,
Implementation Spec 007).

`build_server` binds every tool to one `GameSession` via closure, so the
MCP tool signatures Claude sees never include `campaign_engine` or
`player_character_id` — those are process-level configuration, set once
by whoever launches the server (`westeros mcp serve`, Spec 008's
`scripts/play`), never per-call arguments a model could override.

This toolset is intentionally small (§39: "не давать Claude 100
инструментов"): four read-only/action tools plus `make_diplomatic_offer`
(Spec 013) and `raise_army`/`move_army`/`engage_battle`/`query_known_army`
(Spec 016). More are added by later specs as their domain systems land —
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
        """Look up a location by id: name, type, region, and any armies
        present there."""
        return queries.query_known_location(game, location_id)

    @server.tool()
    def query_known_army(army_id: str) -> dict:
        """Look up an army by id: owner, commander, location, troop
        composition, morale, supplies, fatigue, cohesion."""
        return queries.query_known_army(game, army_id)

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

    @server.tool()
    def raise_army(
        army_id: str,
        owner_house_id: str,
        location_id: str,
        commander_character_id: str | None = None,
        levies: int = 0,
        men_at_arms: int = 0,
        knights: int = 0,
        archers: int = 0,
        cavalry: int = 0,
        mercenaries: int = 0,
    ) -> dict:
        """Raise a new army for a house at a location, with the given
        troop composition. An army needs at least one soldier."""
        return commands.raise_army(
            game,
            army_id,
            owner_house_id,
            location_id,
            commander_character_id=commander_character_id,
            levies=levies,
            men_at_arms=men_at_arms,
            knights=knights,
            archers=archers,
            cavalry=cavalry,
            mercenaries=mercenaries,
        )

    @server.tool()
    def move_army(army_id: str, destination_id: str) -> dict:
        """March an army toward another location by horse or ship (never
        by dragon). Starts the march; call advance_time to let it play
        out, same as travel."""
        return commands.move_army(game, army_id, destination_id)

    @server.tool()
    def engage_battle(
        attacker_army_id: str,
        defender_army_id: str,
        attacker_dragon_id: str | None = None,
        defender_dragon_id: str | None = None,
    ) -> dict:
        """Order one army to attack another at the same location. Both
        armies must belong to different houses. A dragon may join either
        side only if it's ridden by that army's own commander and
        present at the same location. The simulation decides the
        winner — not you."""
        return commands.engage_battle(
            game,
            attacker_army_id,
            defender_army_id,
            attacker_dragon_id=attacker_dragon_id,
            defender_dragon_id=defender_dragon_id,
        )

    return server
