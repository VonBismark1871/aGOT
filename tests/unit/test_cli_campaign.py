from __future__ import annotations

from typer.testing import CliRunner

from westeros_sim.cli import app

runner = CliRunner()


def _write(path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)


def _make_lore_and_scenario(tmp_path):
    lore_src = tmp_path / "lore_src"
    _write(
        lore_src / "locations" / "locations.yaml",
        "- id: dragonstone\n  name: Dragonstone\n  type: castle\n",
    )
    _write(
        lore_src / "characters" / "characters.yaml",
        "- id: jacaerys_velaryon\n  name: Jacaerys Velaryon\n  sex: male\n",
    )
    lore_path = tmp_path / "lore.sqlite"

    result = runner.invoke(
        app, ["lore", "compile", "--source", str(lore_src), "--output", str(lore_path)]
    )
    assert result.exit_code == 0, result.output

    scenarios_dir = tmp_path / "scenarios"
    scenario_dir = scenarios_dir / "test_scenario"
    _write(
        scenario_dir / "scenario.yaml",
        "id: test_scenario\nname: Test\n"
        "base_date: {year: 130, moon: 1, day: 6}\n"
        "player_character_id: jacaerys_velaryon\nrng_seed: 1\n",
    )
    _write(
        scenario_dir / "overrides.yaml",
        "characters:\n"
        "  jacaerys_velaryon: {alive: true, location_id: dragonstone}\n",
    )
    return lore_path, scenarios_dir


def test_campaign_new_creates_a_campaign_file(tmp_path) -> None:
    lore_path, scenarios_dir = _make_lore_and_scenario(tmp_path)
    output = tmp_path / "campaign.sqlite"

    result = runner.invoke(
        app,
        [
            "campaign",
            "new",
            "test_scenario",
            "--output",
            str(output),
            "--lore",
            str(lore_path),
            "--scenarios-dir",
            str(scenarios_dir),
        ],
    )

    assert result.exit_code == 0, result.output
    assert output.exists()


def test_campaign_new_refuses_to_overwrite_existing_file(tmp_path) -> None:
    lore_path, scenarios_dir = _make_lore_and_scenario(tmp_path)
    output = tmp_path / "campaign.sqlite"
    output.write_bytes(b"not a real campaign")

    result = runner.invoke(
        app,
        [
            "campaign",
            "new",
            "test_scenario",
            "--output",
            str(output),
            "--lore",
            str(lore_path),
            "--scenarios-dir",
            str(scenarios_dir),
        ],
    )

    assert result.exit_code == 1
    assert output.read_bytes() == b"not a real campaign"
