from __future__ import annotations

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from westeros_sim.lore.compiler import compile_lore
from westeros_sim.persistence.engine import create_campaign_engine
from westeros_sim.persistence.models.campaign import CampaignRow
from westeros_sim.persistence.models.characters import CharacterRow, CharacterStateRow
from westeros_sim.persistence.models.titles import TitleHolderRow
from westeros_sim.scenarios.loader import (
    ScenarioValidationError,
    bootstrap_campaign_from_scenario,
    load_scenario,
)


def _write(path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)


@pytest.fixture
def lore_path(tmp_path):
    src = tmp_path / "lore_src"
    _write(
        src / "locations" / "locations.yaml",
        "- id: dragonstone\n  name: Dragonstone\n  type: castle\n"
        "- id: kings_landing\n  name: King's Landing\n  type: city\n",
    )
    _write(
        src / "houses" / "houses.yaml",
        "- id: house_targaryen\n  name: House Targaryen\n  seat_location_id: dragonstone\n",
    )
    _write(
        src / "characters" / "characters.yaml",
        "- id: jacaerys_velaryon\n  name: Jacaerys Velaryon\n  sex: male\n"
        "  house_id: house_targaryen\n"
        "- id: rhaenyra_targaryen\n  name: Rhaenyra Targaryen\n  sex: female\n"
        "  house_id: house_targaryen\n"
        "- id: aegon_ii_targaryen\n  name: Aegon II Targaryen\n  sex: male\n"
        "  house_id: house_targaryen\n",
    )
    _write(
        src / "titles" / "titles.yaml",
        "- id: iron_throne\n  name: The Iron Throne\n"
        "  territory_location_id: kings_landing\n"
        "  initial_holder_character_id: aegon_ii_targaryen\n",
    )

    output = tmp_path / "lore.sqlite"
    compile_lore(src, output)
    return output


def _write_scenario(
    scenario_dir,
    *,
    overrides_yaml: str,
    titles_yaml: str = "",
    knowledge_yaml: str = "",
    goals_yaml: str = "",
) -> None:
    _write(
        scenario_dir / "scenario.yaml",
        "id: test_scenario\n"
        "name: Test Scenario\n"
        "base_date: {year: 130, moon: 1, day: 6}\n"
        "player_character_id: jacaerys_velaryon\n"
        "rng_seed: 42\n",
    )
    _write(
        scenario_dir / "overrides.yaml",
        f"characters:\n{overrides_yaml}\n" + (f"titles:\n{titles_yaml}\n" if titles_yaml else ""),
    )
    if knowledge_yaml:
        _write(scenario_dir / "initial_knowledge.yaml", knowledge_yaml)
    if goals_yaml:
        _write(scenario_dir / "initial_goals.yaml", goals_yaml)


def test_load_scenario_parses_manifest_and_overrides(tmp_path) -> None:
    scenario_dir = tmp_path / "scenario"
    _write_scenario(
        scenario_dir,
        overrides_yaml=(
            "  jacaerys_velaryon: {alive: true, location_id: dragonstone, health: 0.85}\n"
            "  rhaenyra_targaryen: {alive: false}\n"
        ),
    )
    scenario = load_scenario(scenario_dir)
    assert scenario.manifest.id == "test_scenario"
    assert scenario.manifest.base_date.year == 130
    assert scenario.overrides.characters["jacaerys_velaryon"].location_id == "dragonstone"
    assert scenario.overrides.characters["rhaenyra_targaryen"].alive is False


def test_bootstrap_creates_campaign_with_overridden_state(tmp_path, lore_path) -> None:
    scenario_dir = tmp_path / "scenario"
    _write_scenario(
        scenario_dir,
        overrides_yaml=(
            "  jacaerys_velaryon: {alive: true, location_id: dragonstone, health: 0.85}\n"
            "  rhaenyra_targaryen: {alive: false}\n"
            "  aegon_ii_targaryen: {alive: true, location_id: kings_landing, health: 0.3}\n"
        ),
    )
    campaign_path = tmp_path / "campaign.sqlite"
    engine = create_campaign_engine(campaign_path)
    campaign_id = bootstrap_campaign_from_scenario(scenario_dir, lore_path, engine)
    assert campaign_id

    with Session(engine) as session:
        campaign = session.execute(select(CampaignRow)).scalar_one()
        assert campaign.world_revision == 0
        assert (campaign.clock_year, campaign.clock_moon, campaign.clock_day) == (130, 1, 6)

        # every lore character gets an identity row, regardless of overrides
        assert session.get(CharacterRow, "jacaerys_velaryon") is not None
        assert session.get(CharacterRow, "rhaenyra_targaryen") is not None

        jace_state = session.get(CharacterStateRow, "jacaerys_velaryon")
        assert jace_state.alive is True
        assert jace_state.location_id == "dragonstone"
        assert jace_state.health == 0.85

        rhaenyra_state = session.get(CharacterStateRow, "rhaenyra_targaryen")
        assert rhaenyra_state.alive is False
        assert rhaenyra_state.location_id is None

        throne = session.get(TitleHolderRow, "iron_throne")
        assert throne.holder_character_id == "aegon_ii_targaryen"


def test_title_not_mentioned_in_overrides_keeps_lore_default(tmp_path, lore_path) -> None:
    scenario_dir = tmp_path / "scenario"
    _write_scenario(
        scenario_dir,
        overrides_yaml=(
            "  jacaerys_velaryon: {alive: true, location_id: dragonstone}\n"
            "  rhaenyra_targaryen: {alive: false}\n"
            "  aegon_ii_targaryen: {alive: true, location_id: kings_landing}\n"
        ),
        # no titles: section at all
    )
    campaign_path = tmp_path / "campaign.sqlite"
    engine = create_campaign_engine(campaign_path)
    bootstrap_campaign_from_scenario(scenario_dir, lore_path, engine)

    with Session(engine) as session:
        throne = session.get(TitleHolderRow, "iron_throne")
        assert throne.holder_character_id == "aegon_ii_targaryen"


def test_title_override_can_vacate_a_lore_default_holder(tmp_path, lore_path) -> None:
    scenario_dir = tmp_path / "scenario"
    _write_scenario(
        scenario_dir,
        overrides_yaml=(
            "  jacaerys_velaryon: {alive: true, location_id: dragonstone}\n"
            "  rhaenyra_targaryen: {alive: false}\n"
            "  aegon_ii_targaryen: {alive: true, location_id: kings_landing}\n"
        ),
        titles_yaml="  iron_throne: null\n",
    )
    campaign_path = tmp_path / "campaign.sqlite"
    engine = create_campaign_engine(campaign_path)
    bootstrap_campaign_from_scenario(scenario_dir, lore_path, engine)

    with Session(engine) as session:
        throne = session.get(TitleHolderRow, "iron_throne")
        assert throne.holder_character_id is None


def test_alive_character_without_location_is_rejected(tmp_path, lore_path) -> None:
    scenario_dir = tmp_path / "scenario"
    _write_scenario(
        scenario_dir,
        overrides_yaml=(
            "  jacaerys_velaryon: {alive: true}\n"
            "  rhaenyra_targaryen: {alive: false}\n"
            "  aegon_ii_targaryen: {alive: true, location_id: kings_landing}\n"
        ),
    )
    campaign_path = tmp_path / "campaign.sqlite"
    engine = create_campaign_engine(campaign_path)
    with pytest.raises(ScenarioValidationError) as exc_info:
        bootstrap_campaign_from_scenario(scenario_dir, lore_path, engine)
    assert any("no location_id" in e for e in exc_info.value.errors)
    # validation runs before any writes, so the campaign file is never created
    assert not campaign_path.exists()


def test_unknown_player_character_id_is_rejected(tmp_path, lore_path) -> None:
    scenario_dir = tmp_path / "scenario"
    _write(
        scenario_dir / "scenario.yaml",
        "id: test_scenario\n"
        "name: Test Scenario\n"
        "base_date: {year: 130, moon: 1, day: 6}\n"
        "player_character_id: nobody_defined\n"
        "rng_seed: 42\n",
    )
    _write(scenario_dir / "overrides.yaml", "characters: {}\n")

    campaign_path = tmp_path / "campaign.sqlite"
    engine = create_campaign_engine(campaign_path)
    with pytest.raises(ScenarioValidationError) as exc_info:
        bootstrap_campaign_from_scenario(scenario_dir, lore_path, engine)
    assert any("unknown player_character_id" in e for e in exc_info.value.errors)


def test_unknown_location_in_override_is_rejected(tmp_path, lore_path) -> None:
    scenario_dir = tmp_path / "scenario"
    _write_scenario(
        scenario_dir,
        overrides_yaml=(
            "  jacaerys_velaryon: {alive: true, location_id: nowhere}\n"
            "  rhaenyra_targaryen: {alive: false}\n"
            "  aegon_ii_targaryen: {alive: true, location_id: kings_landing}\n"
        ),
    )
    campaign_path = tmp_path / "campaign.sqlite"
    engine = create_campaign_engine(campaign_path)
    with pytest.raises(ScenarioValidationError) as exc_info:
        bootstrap_campaign_from_scenario(scenario_dir, lore_path, engine)
    assert any("unknown" in e and "nowhere" in e for e in exc_info.value.errors)


_BASE_OVERRIDES = (
    "  jacaerys_velaryon: {alive: true, location_id: dragonstone}\n"
    "  rhaenyra_targaryen: {alive: false}\n"
    "  aegon_ii_targaryen: {alive: true, location_id: kings_landing}\n"
)


def test_claims_and_beliefs_are_seeded(tmp_path, lore_path) -> None:
    scenario_dir = tmp_path / "scenario"
    _write_scenario(
        scenario_dir,
        overrides_yaml=_BASE_OVERRIDES,
        knowledge_yaml=(
            "claims:\n"
            "  - id: claim_rhaenyra_alive\n"
            "    subject_id: rhaenyra_targaryen\n"
            "    predicate: alive\n"
            "    value: false\n"
            "    description: Rhaenyra died at the Gullet.\n"
            "beliefs:\n"
            "  - character_id: jacaerys_velaryon\n"
            "    claim_id: claim_rhaenyra_alive\n"
            "    believed_value: false\n"
            "    confidence: 1.0\n"
            "    source: witnessed\n"
        ),
    )
    campaign_path = tmp_path / "campaign.sqlite"
    engine = create_campaign_engine(campaign_path)
    bootstrap_campaign_from_scenario(scenario_dir, lore_path, engine)

    from westeros_sim.persistence.models.knowledge import BeliefRow, ClaimRow

    with Session(engine) as session:
        claim = session.get(ClaimRow, "claim_rhaenyra_alive")
        assert claim is not None
        assert claim.value is False

        belief = session.get(BeliefRow, ("jacaerys_velaryon", "claim_rhaenyra_alive"))
        assert belief is not None
        assert belief.confidence == 1.0


def test_claim_with_unknown_subject_is_rejected(tmp_path, lore_path) -> None:
    scenario_dir = tmp_path / "scenario"
    _write_scenario(
        scenario_dir,
        overrides_yaml=_BASE_OVERRIDES,
        knowledge_yaml=(
            "claims:\n"
            "  - id: claim_bad\n"
            "    subject_id: nobody_defined\n"
            "    predicate: alive\n"
            "    value: true\n"
            "    description: bad\n"
        ),
    )
    campaign_path = tmp_path / "campaign.sqlite"
    engine = create_campaign_engine(campaign_path)
    with pytest.raises(ScenarioValidationError) as exc_info:
        bootstrap_campaign_from_scenario(scenario_dir, lore_path, engine)
    assert any("unknown subject_id" in e for e in exc_info.value.errors)


def test_belief_referencing_unknown_claim_is_rejected(tmp_path, lore_path) -> None:
    scenario_dir = tmp_path / "scenario"
    _write_scenario(
        scenario_dir,
        overrides_yaml=_BASE_OVERRIDES,
        knowledge_yaml=(
            "beliefs:\n"
            "  - character_id: jacaerys_velaryon\n"
            "    claim_id: claim_does_not_exist\n"
            "    believed_value: true\n"
            "    confidence: 0.5\n"
            "    source: rumor\n"
        ),
    )
    campaign_path = tmp_path / "campaign.sqlite"
    engine = create_campaign_engine(campaign_path)
    with pytest.raises(ScenarioValidationError) as exc_info:
        bootstrap_campaign_from_scenario(scenario_dir, lore_path, engine)
    assert any("unknown claim_id" in e for e in exc_info.value.errors)


def test_duplicate_claim_id_is_rejected(tmp_path, lore_path) -> None:
    scenario_dir = tmp_path / "scenario"
    _write_scenario(
        scenario_dir,
        overrides_yaml=_BASE_OVERRIDES,
        knowledge_yaml=(
            "claims:\n"
            "  - id: claim_dup\n"
            "    subject_id: jacaerys_velaryon\n"
            "    predicate: alive\n"
            "    value: true\n"
            "    description: one\n"
            "  - id: claim_dup\n"
            "    subject_id: rhaenyra_targaryen\n"
            "    predicate: alive\n"
            "    value: false\n"
            "    description: two\n"
        ),
    )
    campaign_path = tmp_path / "campaign.sqlite"
    engine = create_campaign_engine(campaign_path)
    with pytest.raises(ScenarioValidationError) as exc_info:
        bootstrap_campaign_from_scenario(scenario_dir, lore_path, engine)
    assert any("duplicate claim id" in e for e in exc_info.value.errors)


def test_goals_are_seeded_and_schedule_a_strategic_tick(tmp_path, lore_path) -> None:
    scenario_dir = tmp_path / "scenario"
    _write_scenario(
        scenario_dir,
        overrides_yaml=_BASE_OVERRIDES,
        goals_yaml=(
            "goals:\n"
            "  - id: goal_jace_be_at_kings_landing\n"
            "    character_id: jacaerys_velaryon\n"
            "    type: be_at\n"
            "    target_id: kings_landing\n"
            "    priority: 0.5\n"
            "    utility: 0.5\n"
        ),
    )
    campaign_path = tmp_path / "campaign.sqlite"
    engine = create_campaign_engine(campaign_path)
    bootstrap_campaign_from_scenario(scenario_dir, lore_path, engine)

    from westeros_sim.persistence.models.goals import GoalRow
    from westeros_sim.persistence.models.scheduled_events import ScheduledEventRow

    with Session(engine) as session:
        goal = session.get(GoalRow, "goal_jace_be_at_kings_landing")
        assert goal is not None
        assert goal.target_id == "kings_landing"

        ticks = session.execute(
            select(ScheduledEventRow).where(ScheduledEventRow.type == "strategic_tick")
        ).scalars().all()
        assert len(ticks) == 1
        assert ticks[0].payload["character_ids"] == ["jacaerys_velaryon"]


def test_no_goals_means_no_strategic_tick_is_scheduled(tmp_path, lore_path) -> None:
    scenario_dir = tmp_path / "scenario"
    _write_scenario(scenario_dir, overrides_yaml=_BASE_OVERRIDES)
    campaign_path = tmp_path / "campaign.sqlite"
    engine = create_campaign_engine(campaign_path)
    bootstrap_campaign_from_scenario(scenario_dir, lore_path, engine)

    from westeros_sim.persistence.models.scheduled_events import ScheduledEventRow

    with Session(engine) as session:
        ticks = session.execute(
            select(ScheduledEventRow).where(ScheduledEventRow.type == "strategic_tick")
        ).scalars().all()
        assert ticks == []


def test_goal_for_character_not_in_overrides_is_rejected(tmp_path, lore_path) -> None:
    scenario_dir = tmp_path / "scenario"
    _write_scenario(
        scenario_dir,
        overrides_yaml=_BASE_OVERRIDES,
        goals_yaml=(
            "goals:\n"
            "  - id: goal_bad\n"
            "    character_id: nobody_in_play\n"
            "    type: be_at\n"
            "    target_id: kings_landing\n"
            "    priority: 0.5\n"
            "    utility: 0.5\n"
        ),
    )
    campaign_path = tmp_path / "campaign.sqlite"
    engine = create_campaign_engine(campaign_path)
    with pytest.raises(ScenarioValidationError) as exc_info:
        bootstrap_campaign_from_scenario(scenario_dir, lore_path, engine)
    assert any("is not in overrides.characters" in e for e in exc_info.value.errors)


def test_be_at_goal_without_target_id_is_rejected(tmp_path, lore_path) -> None:
    scenario_dir = tmp_path / "scenario"
    _write_scenario(
        scenario_dir,
        overrides_yaml=_BASE_OVERRIDES,
        goals_yaml=(
            "goals:\n"
            "  - id: goal_bad\n"
            "    character_id: jacaerys_velaryon\n"
            "    type: be_at\n"
            "    priority: 0.5\n"
            "    utility: 0.5\n"
        ),
    )
    campaign_path = tmp_path / "campaign.sqlite"
    engine = create_campaign_engine(campaign_path)
    with pytest.raises(ScenarioValidationError) as exc_info:
        bootstrap_campaign_from_scenario(scenario_dir, lore_path, engine)
    assert any("needs target_id" in e for e in exc_info.value.errors)
