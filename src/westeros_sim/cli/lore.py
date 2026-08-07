"""`westeros lore ...` — the human-facing entry point to the lore compiler
(docs/architecture.md §57, Implementation Spec 004).
"""

from __future__ import annotations

from pathlib import Path

import typer

from westeros_sim.lore.compiler import LoreValidationError, compile_lore

app = typer.Typer(name="lore", help="Validate and compile lore YAML into lore.sqlite.")

DEFAULT_SOURCE = Path("data/lore_src")
DEFAULT_OUTPUT = Path("data/lore.sqlite")


@app.command()
def compile(  # noqa: A001 - `compile` is the clearest name for this subcommand
    source: Path = typer.Option(DEFAULT_SOURCE, help="Directory of lore_src YAML."),  # noqa: B008
    output: Path = typer.Option(DEFAULT_OUTPUT, help="Where to write lore.sqlite."),  # noqa: B008
) -> None:
    """Validate SOURCE and compile it into OUTPUT, replacing any file
    already there. Fails with every validation error found, not just the
    first."""
    try:
        bundle = compile_lore(source, output)
    except LoreValidationError as exc:
        typer.secho(f"Lore validation failed with {len(exc.errors)} error(s):", fg="red")
        for error in exc.errors:
            typer.echo(f"  - {error}")
        raise typer.Exit(code=1) from exc

    counts = bundle.counts()
    typer.secho(f"Compiled {output}", fg="green")
    for category, count in counts.items():
        typer.echo(f"  {category}: {count}")
