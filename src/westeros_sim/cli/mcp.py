"""`westeros mcp serve` — launches the game-master MCP server over stdio
(docs/architecture.md §46-§48, §82).

This is the process `.claude/agents/game-master.md` (Spec 008) and
`scripts/play` point Claude Code at. It is deliberately *not* the same
process as `claude` in development mode — see §47's two-modes split.
"""

from __future__ import annotations

from pathlib import Path

import typer

from westeros_sim.mcp.context import GameSession
from westeros_sim.mcp.server import build_server
from westeros_sim.persistence.engine import create_campaign_engine

app = typer.Typer(name="mcp", help="Run the game-master MCP server.")

_CAMPAIGN_OPTION = typer.Option(
    ..., "--campaign", "-c", help="Path to an existing campaign.sqlite."
)
_PLAYER_OPTION = typer.Option(
    ..., "--player", "-p", help="Character id the connected player plays."
)


@app.command()
def serve(
    campaign: Path = _CAMPAIGN_OPTION,
    player: str = _PLAYER_OPTION,
) -> None:
    """Run the MCP server over stdio, bound to CAMPAIGN and PLAYER."""
    if not campaign.exists():
        typer.secho(f"{campaign} does not exist.", fg="red")
        raise typer.Exit(code=1)

    engine = create_campaign_engine(campaign)
    game = GameSession(engine=engine, player_character_id=player)
    server = build_server(game)
    server.run(transport="stdio")
