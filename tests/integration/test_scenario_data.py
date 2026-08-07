"""Bootstraps the real `gullet_jace_survives` scenario from the real
`data/lore_src` — the flagship Spec 005 test: the whole alternate-history
premise (docs/architecture.md's "Альтернативные факты сценария") must
produce a consistent, invariant-passing starting world.
"""

from __future__ import annotations

from pathlib import Path

from sqlalchemy.orm import Session

from westeros_sim.lore.compiler import compile_lore
from westeros_sim.persistence.engine import create_campaign_engine
from westeros_sim.persistence.models.characters import CharacterRow, CharacterStateRow
from westeros_sim.persistence.models.titles import TitleHolderRow
from westeros_sim.scenarios.loader import bootstrap_campaign_from_scenario

REPO_ROOT = Path(__file__).resolve().parents[2]
LORE_SRC = REPO_ROOT / "data" / "lore_src"
SCENARIO_DIR = REPO_ROOT / "data" / "scenarios" / "gullet_jace_survives"


def test_gullet_jace_survives_bootstraps_a_consistent_campaign(tmp_path) -> None:
    lore_path = tmp_path / "lore.sqlite"
    compile_lore(LORE_SRC, lore_path)

    campaign_path = tmp_path / "campaign.sqlite"
    engine = create_campaign_engine(campaign_path)
    bootstrap_campaign_from_scenario(SCENARIO_DIR, lore_path, engine)

    with Session(engine) as session:
        # every lore character exists as identity, in play or not
        assert session.get(CharacterRow, "otto_hightower") is not None
        assert session.get(CharacterRow, "laenor_velaryon") is not None  # background-only

        jace = session.get(CharacterStateRow, "jacaerys_velaryon")
        assert jace.alive is True
        assert jace.location_id == "dragonstone"

        rhaenyra = session.get(CharacterStateRow, "rhaenyra_targaryen")
        assert rhaenyra.alive is False

        # the scenario's central premise: Viserys's true state is alive
        # and captive, independent of what anyone believes (§14)
        viserys = session.get(CharacterStateRow, "viserys_the_younger")
        assert viserys.alive is True

        # background-only lore characters never got a character_state row
        assert session.get(CharacterStateRow, "laenor_velaryon") is None

        # the succession question is genuinely open
        prince_of_dragonstone = session.get(TitleHolderRow, "prince_of_dragonstone")
        assert prince_of_dragonstone.holder_character_id is None

        iron_throne = session.get(TitleHolderRow, "iron_throne")
        assert iron_throne.holder_character_id == "aegon_ii_targaryen"
