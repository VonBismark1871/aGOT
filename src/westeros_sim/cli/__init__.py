"""The `westeros` CLI.

Playing the game must never require an LLM (docs/architecture.md §98) —
gameplay subcommands (`travel`, `negotiate`, `advance-time`, ...) are
added here per bounded context starting with Implementation Spec 002+,
calling the same `application.commands`/`application.queries` the MCP
server uses. This skeleton only wires up the entry point.
"""

from __future__ import annotations

import typer

from westeros_sim import __version__
from westeros_sim.cli import campaign as campaign_cli
from westeros_sim.cli import lore as lore_cli
from westeros_sim.cli import mcp as mcp_cli

app = typer.Typer(
    name="westeros",
    help="Deterministic engine for the Westeros political simulation.",
    no_args_is_help=True,
)
app.add_typer(lore_cli.app)
app.add_typer(campaign_cli.app)
app.add_typer(mcp_cli.app)


@app.callback()
def main() -> None:
    """Deterministic engine for the Westeros political simulation.

    Kept as an explicit callback (rather than relying on Typer's
    single-command shortcut) so that subcommands stay addressable by name
    as more are added starting with Implementation Spec 002 — see
    docs/architecture.md §98.
    """


@app.command()
def version() -> None:
    """Print the engine version."""
    typer.echo(__version__)


if __name__ == "__main__":
    app()
