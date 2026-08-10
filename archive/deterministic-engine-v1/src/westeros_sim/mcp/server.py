"""The MCP server itself (docs/architecture.md §39-§48, §82,
Implementation Spec 007).

`build_server` binds every tool to one `GameSession` via closure, so the
MCP tool signatures Claude sees never include `campaign_engine` or
`player_character_id` — those are process-level configuration, set once
by whoever launches the server (`westeros mcp serve`, Spec 008's
`scripts/play`), never per-call arguments a model could override.

This toolset is intentionally small (§39: "не давать Claude 100
инструментов"): four read-only/action tools plus `make_diplomatic_offer`
(Spec 013), `raise_army`/`move_army`/`engage_battle`/`query_known_army`
(Spec 016), `start_assassination_plot`/`query_known_plot`/`query_known_
threats` (Spec 018, the last added in Spec 020), `start_spy_mission`/
`query_known_secret`/`query_known_rumors_at` (Spec 019), `speak_to`
(Spec 021, a no-mechanical-effect conversation tool for characterization),
and `start_siege`/`query_known_siege` (Spec 022). Spec 020 adds no new
tools — NPCs now pursue three more goal types (`improve_relationship`,
`eliminate_rival`, `raise_army`) entirely through the strategic tick, the
exact same commands these tools already expose, with no player action
required. Spec 023 adds no new tools either — `engage_battle` can now
capture a routed loser's commander, and `make_diplomatic_offer` gained a
`prisoner_released` term to free one, both through existing tools.
More tools are added by later specs as their domain systems land.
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
        """Look up a character by id: name, sex, alive, location, health,
        held_by_house_id (which house currently holds them captive — a
        diplomatic hostage or a battle-captured commander — or None if
        they're free), and father_id/mother_id (None if unknown/not
        recorded) — useful for spotting a title-holder's own potential
        heirs."""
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
    def query_known_plot(plot_id: str) -> dict:
        """Check on a plot: full detail any time if you sponsored or
        participated in it; if you were the target, only once it's no
        longer active (exposed, succeeded, or failed) — an ongoing plot
        against you stays hidden. There is no way to see someone else's
        active secret plot."""
        return queries.query_known_plot(game, plot_id)

    @server.tool()
    def query_known_threats() -> list:
        """Every resolved plot (exposed, succeeded, or failed) that
        targeted you — how you'd learn a plot ever existed, since you
        can't look one up by id without already knowing it. An active
        plot against you never appears here."""
        return queries.query_known_threats(game)

    @server.tool()
    def query_known_secret(secret_id: str) -> dict:
        """Check a secret's truth — but only one you've actually learned
        (via a succeeded discover_secret mission). There is no way to
        browse what secrets exist."""
        return queries.query_known_secret(game, secret_id)

    @server.tool()
    def query_known_rumors_at(location_id: str) -> list:
        """Every rumor currently circulating at a location — public to
        anyone there."""
        return queries.query_known_rumors_at(game, location_id)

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
        title_offered: str | None = None,
        marriage_offered: bool = False,
        betrothal_offered: bool = False,
        hostage_offered: str | None = None,
        military_support_pledged: bool = False,
        fleet_support_pledged: bool = False,
        prisoner_released: str | None = None,
    ) -> dict:
        """Propose terms to another character — combine any of:
        recognition (ask them to recognize your claim/legitimacy),
        non_aggression, gold_promised, title_offered (a title_id you
        currently hold), marriage_offered/betrothal_offered (you and the
        recipient), hostage_offered (a character_id from your own house
        you'll send to live at their court), military_support_pledged,
        fleet_support_pledged, prisoner_released (a character_id your
        house currently holds captive — from a battle capture — that
        you're offering to set free). Whether they accept is decided by
        the simulation from their relationship toward you and the
        offer's own value — not by how persuasively you phrase it. Every
        term with a real precondition (can't offer gold you don't have,
        a title you don't hold, marry someone already married, send a
        hostage who isn't yours to send, release a prisoner your house
        doesn't actually hold) is checked before the offer is even
        evaluated. Acceptance applies every term's real effect
        immediately: gold moves, the title transfers, the marriage/
        betrothal is recorded, the hostage relocates, the prisoner is
        freed — and adjusts relationships accordingly."""
        return commands.make_diplomatic_offer(
            game,
            recipient_id,
            recognition=recognition,
            non_aggression=non_aggression,
            gold_promised=gold_promised,
            title_offered=title_offered,
            marriage_offered=marriage_offered,
            betrothal_offered=betrothal_offered,
            hostage_offered=hostage_offered,
            military_support_pledged=military_support_pledged,
            fleet_support_pledged=fleet_support_pledged,
            prisoner_released=prisoner_released,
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
        winner — not you. If the losing side breaks and routs, their
        commander (if any) risks being captured — held by the winning
        house (query_known_character's held_by_house_id) until released,
        e.g. through make_diplomatic_offer's prisoner_released term."""
        return commands.engage_battle(
            game,
            attacker_army_id,
            defender_army_id,
            attacker_dragon_id=attacker_dragon_id,
            defender_dragon_id=defender_dragon_id,
        )

    @server.tool()
    def start_assassination_plot(
        plot_id: str,
        target_id: str,
        participant_ids: list[str] | None = None,
        resources: float = 0.0,
    ) -> dict:
        """Begin a plot against another character's life — not an
        instant kill. The plot needs time to develop (advance_time to let
        it tick forward): each tick it either gets exposed (and stops
        there, the target unharmed) or makes progress; once fully
        developed, one final attempt is made that can still fail. More
        participant_ids means more conspirators but lower secrecy.
        resources (gold, spent immediately from your house's treasury)
        is optional. Use query_known_plot to check on it."""
        return commands.start_assassination_plot(
            game, plot_id, target_id, participant_ids=participant_ids, resources=resources
        )

    @server.tool()
    def start_spy_mission(
        mission_id: str,
        agent_id: str,
        objective: str,
        target_id: str,
        rumor_subject_id: str | None = None,
        rumor_predicate: str | None = None,
        rumor_value: bool | None = None,
    ) -> dict:
        """Send agent_id on a mission. objective is one of:
        discover_army, discover_secret, observe_person, sabotage,
        spread_rumor (target_id: an army_id, secret_id, character_id,
        army_id, or location_id respectively). spread_rumor also needs
        rumor_subject_id/rumor_predicate/rumor_value — the claim you
        want believed at target_id, true or false. Like a plot, this
        takes time (advance_time to progress it) and can be exposed
        before completing; the agent risks capture on exposure. Use
        query_known_secret/query_known_rumors_at to see what a
        succeeded mission actually turned up."""
        return commands.start_spy_mission(
            game,
            mission_id,
            agent_id,
            objective,
            target_id,
            rumor_subject_id=rumor_subject_id,
            rumor_predicate=rumor_predicate,
            rumor_value=rumor_value,
        )

    @server.tool()
    def start_siege(siege_id: str, army_id: str) -> dict:
        """Lay siege to the location where army_id is currently
        stationed. The location must be controlled by a different house
        than army_id's owner, must not already be under siege, and must
        have no enemy army holding the field there (engage_battle first
        if one does). A siege takes time (advance_time to progress it,
        every 7 days) and can end three ways: it succeeds (the location's
        controlling house changes), it breaks (the besieging army's
        morale collapses from attrition or it has no soldiers left), or
        the player lifts it by simply marching the army elsewhere with
        move_army. Use query_known_siege to check on it."""
        return commands.start_siege(game, siege_id, army_id)

    @server.tool()
    def query_known_siege(siege_id: str) -> dict:
        """Check a siege's progress and status. Unlike a plot, a siege
        isn't secret — an army camped outside the walls is visible to
        anyone."""
        return queries.query_known_siege(game, siege_id)

    @server.tool()
    def speak_to(listener_id: str, topic: str | None = None) -> dict:
        """Talk to another character — they must be alive and at your
        current location. topic is an optional free-text label (e.g.
        "the succession", "her father's death") for what the
        conversation was about; the engine only records that it
        happened, not any outcome. This never changes relationships or
        reveals information on its own — it's for atmosphere and
        characterization. Any real persuasion, offer, or discovery still
        needs make_diplomatic_offer, start_spy_mission, or whatever tool
        actually owns that kind of consequence."""
        return commands.speak_to(game, listener_id, topic)

    return server
