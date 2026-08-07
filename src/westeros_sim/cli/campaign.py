"""`westeros campaign ...` (docs/architecture.md §80's "game new").
"""

from __future__ import annotations

from pathlib import Path

import typer

from westeros_sim.persistence.engine import create_campaign_engine
from westeros_sim.scenarios.loader import (
    ScenarioValidationError,
    bootstrap_campaign_from_scenario,
)

app = typer.Typer(name="campaign", help="Create and inspect campaign saves.")

DEFAULT_LORE = Path("data/lore.sqlite")
DEFAULT_SCENARIOS_DIR = Path("data/scenarios")

_SCENARIO_ID_ARG = typer.Argument(help="Scenario directory name under data/scenarios/.")
_OUTPUT_OPTION = typer.Option(..., "--output", "-o", help="Path to write the new campaign.sqlite.")
_LORE_OPTION = typer.Option(DEFAULT_LORE, help="Compiled lore.sqlite to seed from.")
_SCENARIOS_DIR_OPTION = typer.Option(DEFAULT_SCENARIOS_DIR, help="Directory of scenarios.")


@app.command()
def new(
    scenario_id: str = _SCENARIO_ID_ARG,
    output: Path = _OUTPUT_OPTION,
    lore: Path = _LORE_OPTION,
    scenarios_dir: Path = _SCENARIOS_DIR_OPTION,
) -> None:
    """Bootstrap a brand-new campaign.sqlite from SCENARIO_ID."""
    if not lore.exists():
        typer.secho(
            f"{lore} does not exist — run `westeros lore compile` first.", fg="red"
        )
        raise typer.Exit(code=1)

    scenario_dir = scenarios_dir / scenario_id
    if not scenario_dir.is_dir():
        typer.secho(f"no such scenario: {scenario_dir}", fg="red")
        raise typer.Exit(code=1)

    if output.exists():
        typer.secho(f"{output} already exists — refusing to overwrite.", fg="red")
        raise typer.Exit(code=1)

    engine = create_campaign_engine(output)
    try:
        campaign_id = bootstrap_campaign_from_scenario(scenario_dir, lore, engine)
    except ScenarioValidationError as exc:
        output.unlink(missing_ok=True)
        typer.secho(f"Scenario validation failed with {len(exc.errors)} error(s):", fg="red")
        for error in exc.errors:
            typer.echo(f"  - {error}")
        raise typer.Exit(code=1) from exc
    finally:
        engine.dispose()

    typer.secho(f"Created {output} (campaign {campaign_id})", fg="green")
