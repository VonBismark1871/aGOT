from __future__ import annotations

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from westeros_sim.lore.compiler import LoreValidationError, compile_lore, load_and_validate
from westeros_sim.lore.loader import open_lore_engine
from westeros_sim.lore.models import LoreCharacterRow, LoreHouseRow


def _write(path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)


def test_load_and_validate_accepts_a_minimal_valid_tree(tmp_path) -> None:
    _write(
        tmp_path / "houses" / "houses.yaml",
        """
        - id: house_velaryon
          name: House Velaryon
          seat_location_id: driftmark
        """,
    )
    _write(
        tmp_path / "locations" / "locations.yaml",
        """
        - id: driftmark
          name: Driftmark
          type: castle
        """,
    )
    _write(
        tmp_path / "characters" / "characters.yaml",
        """
        - id: corlys_velaryon
          name: Corlys Velaryon
          sex: male
          house_id: house_velaryon
        """,
    )

    bundle = load_and_validate(tmp_path)
    assert bundle.counts() == {
        "characters": 1,
        "houses": 1,
        "locations": 1,
        "dragons": 0,
        "titles": 0,
        "routes": 0,
    }


def test_single_entity_mapping_is_also_accepted(tmp_path) -> None:
    _write(
        tmp_path / "locations" / "dragonstone.yaml",
        """
        id: dragonstone
        name: Dragonstone
        type: castle
        """,
    )
    bundle = load_and_validate(tmp_path)
    assert "dragonstone" in bundle.locations


def test_missing_category_directories_are_treated_as_empty(tmp_path) -> None:
    bundle = load_and_validate(tmp_path)
    assert bundle.counts() == {
        "characters": 0,
        "houses": 0,
        "locations": 0,
        "dragons": 0,
        "titles": 0,
        "routes": 0,
    }


def test_invalid_yaml_field_is_reported(tmp_path) -> None:
    _write(
        tmp_path / "characters" / "characters.yaml",
        """
        - id: bad_character
          name: Bad Character
          sex: not_a_valid_sex
        """,
    )
    with pytest.raises(LoreValidationError) as exc_info:
        load_and_validate(tmp_path)
    assert any("bad_character" in e or "sex" in e for e in exc_info.value.errors)


def test_duplicate_id_within_category_is_reported(tmp_path) -> None:
    _write(
        tmp_path / "locations" / "locations.yaml",
        """
        - id: dragonstone
          name: Dragonstone
          type: castle
        - id: dragonstone
          name: Dragonstone Again
          type: castle
        """,
    )
    with pytest.raises(LoreValidationError) as exc_info:
        load_and_validate(tmp_path)
    assert any("duplicate id" in e for e in exc_info.value.errors)


def test_unknown_cross_reference_is_reported(tmp_path) -> None:
    _write(
        tmp_path / "characters" / "characters.yaml",
        """
        - id: corlys_velaryon
          name: Corlys Velaryon
          sex: male
          house_id: house_that_does_not_exist
        """,
    )
    with pytest.raises(LoreValidationError) as exc_info:
        load_and_validate(tmp_path)
    assert any("unknown house_id" in e for e in exc_info.value.errors)


def test_disputed_parentage_candidates_must_exist(tmp_path) -> None:
    _write(
        tmp_path / "characters" / "characters.yaml",
        """
        - id: jacaerys_velaryon
          name: Jacaerys Velaryon
          sex: male
          parentage:
            status: disputed
            disputed_candidates: [nobody_defined]
        """,
    )
    with pytest.raises(LoreValidationError) as exc_info:
        load_and_validate(tmp_path)
    assert any("disputed_candidates" in e for e in exc_info.value.errors)


def test_compile_lore_writes_a_queryable_sqlite_file(tmp_path) -> None:
    _write(
        tmp_path / "src" / "houses" / "houses.yaml",
        """
        - id: house_velaryon
          name: House Velaryon
        """,
    )
    _write(
        tmp_path / "src" / "characters" / "characters.yaml",
        """
        - id: corlys_velaryon
          name: Corlys Velaryon
          sex: male
          house_id: house_velaryon
          traits: {ambition: 0.4}
          tags: [lord_of_the_tides]
        """,
    )

    output = tmp_path / "lore.sqlite"
    bundle = compile_lore(tmp_path / "src", output)
    assert bundle.counts()["characters"] == 1
    assert output.exists()

    engine = open_lore_engine(output)
    with Session(engine) as session:
        character = session.execute(select(LoreCharacterRow)).scalar_one()
        assert character.name == "Corlys Velaryon"
        assert character.traits == {"ambition": 0.4}
        assert character.tags == ["lord_of_the_tides"]

        house = session.execute(select(LoreHouseRow)).scalar_one()
        assert house.id == "house_velaryon"


def test_compile_lore_overwrites_an_existing_file(tmp_path) -> None:
    from westeros_sim.lore.models import LoreLocationRow

    src = tmp_path / "src"
    _write(
        src / "locations" / "locations.yaml",
        "- id: dragonstone\n  name: Dragonstone\n  type: castle\n"
        "- id: spicetown\n  name: Spicetown\n  type: ruin\n",
    )
    output = tmp_path / "lore.sqlite"
    compile_lore(src, output)

    # recompiling from scratch (fewer entities this time) must not leave
    # rows from the previous compile behind
    _write(
        src / "locations" / "locations.yaml",
        "- id: dragonstone\n  name: Dragonstone\n  type: castle\n",
    )
    compile_lore(src, output)

    engine = open_lore_engine(output)
    with Session(engine) as session:
        rows = session.execute(select(LoreLocationRow)).scalars().all()
        assert {r.id for r in rows} == {"dragonstone"}
