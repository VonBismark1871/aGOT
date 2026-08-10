"""Compiles the real `data/lore_src` tree — this is both a test of the
compiler against real (not synthetic) data and a validation gate on the
lore content itself: a broken cross-reference in `data/lore_src` fails CI
here, not at scenario-bootstrap time.
"""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from westeros_sim.lore.compiler import compile_lore
from westeros_sim.lore.loader import open_lore_engine
from westeros_sim.lore.models import LoreCharacterRow, LoreDragonRow, LoreTitleRow

REPO_ROOT = Path(__file__).resolve().parents[2]
LORE_SRC = REPO_ROOT / "data" / "lore_src"


def test_real_lore_source_compiles_cleanly(tmp_path) -> None:
    bundle = compile_lore(LORE_SRC, tmp_path / "lore.sqlite")
    counts = bundle.counts()

    # matches the Spec 004/Phase 1 vertical-slice minimums (§81)
    assert counts["characters"] >= 15
    assert counts["houses"] >= 6
    assert counts["locations"] >= 10
    assert counts["dragons"] >= 5
    assert counts["routes"] >= 10


def test_jacaerys_has_disputed_parentage_recorded(tmp_path) -> None:
    output = tmp_path / "lore.sqlite"
    compile_lore(LORE_SRC, output)

    with Session(open_lore_engine(output)) as session:
        jace = session.get(LoreCharacterRow, "jacaerys_velaryon")
        assert jace is not None
        assert jace.parentage_status == "disputed"
        assert jace.parentage_disputed_candidates == ["harwin_strong"]
        assert jace.father_id == "laenor_velaryon"


def test_vermax_belongs_to_jacaerys(tmp_path) -> None:
    output = tmp_path / "lore.sqlite"
    compile_lore(LORE_SRC, output)

    with Session(open_lore_engine(output)) as session:
        vermax = session.get(LoreDragonRow, "vermax")
        assert vermax is not None
        assert vermax.rider_character_id == "jacaerys_velaryon"


def test_prince_of_dragonstone_has_no_initial_holder(tmp_path) -> None:
    """The vacant succession is the opening question of the scenario
    (docs/architecture.md §74) — lore must not silently hand it to anyone."""
    output = tmp_path / "lore.sqlite"
    compile_lore(LORE_SRC, output)

    with Session(open_lore_engine(output)) as session:
        title = session.get(LoreTitleRow, "prince_of_dragonstone")
        assert title is not None
        assert title.initial_holder_character_id is None


def test_all_characters_with_a_house_reference_a_real_house(tmp_path) -> None:
    output = tmp_path / "lore.sqlite"
    compile_lore(LORE_SRC, output)

    with Session(open_lore_engine(output)) as session:
        from westeros_sim.lore.models import LoreHouseRow

        house_ids = {h.id for h in session.execute(select(LoreHouseRow)).scalars().all()}
        characters = session.execute(select(LoreCharacterRow)).scalars().all()
        for character in characters:
            if character.house_id is not None:
                assert character.house_id in house_ids
