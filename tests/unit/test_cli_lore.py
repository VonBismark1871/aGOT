from __future__ import annotations

from typer.testing import CliRunner

from westeros_sim.cli import app

runner = CliRunner()


def _write(path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)


def test_lore_compile_succeeds_on_valid_source(tmp_path) -> None:
    source = tmp_path / "src"
    _write(
        source / "locations" / "locations.yaml",
        "- id: dragonstone\n  name: Dragonstone\n  type: castle\n",
    )
    output = tmp_path / "lore.sqlite"

    result = runner.invoke(
        app, ["lore", "compile", "--source", str(source), "--output", str(output)]
    )

    assert result.exit_code == 0, result.output
    assert output.exists()
    assert "locations: 1" in result.output


def test_lore_compile_fails_loudly_on_invalid_source(tmp_path) -> None:
    source = tmp_path / "src"
    _write(
        source / "characters" / "characters.yaml",
        "- id: bad\n  name: Bad\n  sex: not_a_sex\n",
    )
    output = tmp_path / "lore.sqlite"

    result = runner.invoke(
        app, ["lore", "compile", "--source", str(source), "--output", str(output)]
    )

    assert result.exit_code == 1
    assert not output.exists()
