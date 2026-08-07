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

app = typer.Typer(
    name="westeros",
    help="Deterministic engine for the Westeros political simulation.",
    no_args_is_help=True,
)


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
