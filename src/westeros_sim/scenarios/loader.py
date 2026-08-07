"""Bootstraps a new `campaign.sqlite` from compiled `lore.sqlite` plus a
scenario directory (docs/architecture.md §3, §57, §81, Implementation
Spec 005).

Every lore character and location is copied into the campaign as-is
(identity never changes); a scenario then applies `CharacterStateRow` and
`TitleHolderRow` rows on top — this *is* the alternate history: the
`gullet_jace_survives` scenario is nothing but a set of overrides
recording that Rhaenyra died and Jacaerys didn't (docs/architecture.md's
"Альтернативные факты сценария"). Once bootstrap finishes, the scenario
has no further authority — only the simulation does (§4).

Each `LocationRow.controlling_house_id` (Implementation Spec 022) is
seeded from whichever house lists it as a `seat_location_id` — a
location that's nobody's seat starts with no controller and can't be
besieged until some other system gives it one (out of scope for this
spec: only seats are contestable at the start of a campaign).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from westeros_sim.lore.loader import list_characters as list_lore_characters
from westeros_sim.lore.loader import list_dragons as list_lore_dragons
from westeros_sim.lore.loader import list_houses as list_lore_houses
from westeros_sim.lore.loader import list_locations as list_lore_locations
from westeros_sim.lore.loader import list_routes as list_lore_routes
from westeros_sim.lore.loader import list_titles as list_lore_titles
from westeros_sim.lore.loader import open_lore_engine
from westeros_sim.persistence.engine import bootstrap_campaign
from westeros_sim.persistence.invariants import check_invariants
from westeros_sim.persistence.models.characters import CharacterRow, CharacterStateRow
from westeros_sim.persistence.models.dragons import DragonRow, DragonStateRow
from westeros_sim.persistence.models.goals import GoalRow
from westeros_sim.persistence.models.houses import HouseTreasuryRow
from westeros_sim.persistence.models.knowledge import BeliefRow, ClaimRow
from westeros_sim.persistence.models.locations import LocationRow
from westeros_sim.persistence.models.military import ArmyRow
from westeros_sim.persistence.models.routes import RouteRow
from westeros_sim.persistence.models.secrets import SecretRow
from westeros_sim.persistence.models.titles import TitleHolderRow
from westeros_sim.scenarios.schemas import (
    ScenarioArmies,
    ScenarioGoals,
    ScenarioKnowledge,
    ScenarioManifest,
    ScenarioOverrides,
    ScenarioSecrets,
)
from westeros_sim.simulation.ticks import schedule_next_strategic_tick
from westeros_sim.simulation.upkeep import schedule_next_monthly_upkeep


class ScenarioValidationError(Exception):
    """Raised with every problem found in a scenario's overrides."""

    def __init__(self, errors: list[str]) -> None:
        self.errors = errors
        super().__init__("\n".join(errors))


@dataclass
class Scenario:
    manifest: ScenarioManifest
    overrides: ScenarioOverrides
    knowledge: ScenarioKnowledge
    goals: ScenarioGoals
    armies: ScenarioArmies
    secrets: ScenarioSecrets


def load_scenario(scenario_dir: Path) -> Scenario:
    manifest = ScenarioManifest.model_validate(_read_yaml(scenario_dir / "scenario.yaml"))

    overrides_path = scenario_dir / "overrides.yaml"
    overrides_raw = _read_yaml(overrides_path) if overrides_path.exists() else {}
    overrides = ScenarioOverrides.model_validate(overrides_raw)

    knowledge_path = scenario_dir / "initial_knowledge.yaml"
    knowledge_raw = _read_yaml(knowledge_path) if knowledge_path.exists() else {}
    knowledge = ScenarioKnowledge.model_validate(knowledge_raw)

    goals_path = scenario_dir / "initial_goals.yaml"
    goals_raw = _read_yaml(goals_path) if goals_path.exists() else {}
    goals = ScenarioGoals.model_validate(goals_raw)

    armies_path = scenario_dir / "initial_armies.yaml"
    armies_raw = _read_yaml(armies_path) if armies_path.exists() else {}
    armies = ScenarioArmies.model_validate(armies_raw)

    secrets_path = scenario_dir / "initial_secrets.yaml"
    secrets_raw = _read_yaml(secrets_path) if secrets_path.exists() else {}
    secrets = ScenarioSecrets.model_validate(secrets_raw)

    return Scenario(
        manifest=manifest, overrides=overrides, knowledge=knowledge, goals=goals,
        armies=armies, secrets=secrets,
    )


def bootstrap_campaign_from_scenario(
    scenario_dir: Path,
    lore_path: Path,
    campaign_engine: Engine,
) -> str:
    """Validate `scenario_dir` against the lore compiled at `lore_path`,
    then create+seed a brand-new campaign on `campaign_engine`. Returns
    the new campaign id."""
    scenario = load_scenario(scenario_dir)
    lore_engine = open_lore_engine(lore_path)

    with Session(lore_engine) as lore_session:
        lore_characters = {c.id: c for c in list_lore_characters(lore_session)}
        lore_locations = {loc.id: loc for loc in list_lore_locations(lore_session)}
        lore_titles = {t.id: t for t in list_lore_titles(lore_session)}
        lore_routes = {r.id: r for r in list_lore_routes(lore_session)}
        lore_houses = {h.id: h for h in list_lore_houses(lore_session)}
        lore_dragons = {d.id: d for d in list_lore_dragons(lore_session)}
    lore_engine.dispose()

    errors = _validate_scenario(
        scenario, lore_characters, lore_locations, lore_titles, lore_houses, lore_dragons
    )
    if errors:
        raise ScenarioValidationError(errors)

    campaign_id = bootstrap_campaign(
        campaign_engine,
        scenario_id=scenario.manifest.id,
        rng_seed=scenario.manifest.rng_seed,
        start_date=scenario.manifest.base_date,
    )

    seat_controllers = {
        house.seat_location_id: house_id
        for house_id, house in lore_houses.items()
        if house.seat_location_id is not None
    }
    with Session(campaign_engine) as session:
        for location in lore_locations.values():
            session.add(
                LocationRow(
                    id=location.id,
                    name=location.name,
                    type=location.type,
                    region=location.region,
                    pos_x=location.pos_x,
                    pos_y=location.pos_y,
                    controlling_house_id=seat_controllers.get(location.id),
                )
            )
        for character in lore_characters.values():
            session.add(
                CharacterRow(
                    id=character.id,
                    name=character.name,
                    sex=character.sex,
                    birth_year=character.birth_year,
                    birth_moon=character.birth_moon,
                    birth_day=character.birth_day,
                    house_id=character.house_id,
                )
            )
        for house_id in lore_houses:
            override = scenario.overrides.houses.get(house_id)
            session.add(
                HouseTreasuryRow(
                    house_id=house_id,
                    gold=override.gold if override else 0.0,
                    monthly_income=override.monthly_income if override else 0.0,
                    monthly_expenses=override.monthly_expenses if override else 0.0,
                )
            )
        for dragon_id, lore_dragon in lore_dragons.items():
            session.add(
                DragonRow(
                    id=dragon_id,
                    name=lore_dragon.name,
                    rider_character_id=lore_dragon.rider_character_id,
                    hatch_year=lore_dragon.hatch_year,
                )
            )
        for route in lore_routes.values():
            session.add(
                RouteRow(
                    id=route.id,
                    from_location_id=route.from_location_id,
                    to_location_id=route.to_location_id,
                    modes=list(route.modes),
                    distance=route.distance,
                    travel_days=dict(route.travel_days),
                )
            )
        session.flush()

        for character in lore_characters.values():
            # a second pass, not part of the insert loop above: self-
            # referential father_id/mother_id can't be set at insert
            # time without guaranteeing parents are copied in before
            # their children (PRAGMA foreign_keys=ON enforces the FK
            # immediately) — only ever seeded when the parent is itself
            # part of this campaign's character roster (Implementation
            # Spec 024)
            father_known = character.father_id in lore_characters
            mother_known = character.mother_id in lore_characters
            if not father_known and not mother_known:
                continue
            row = session.get(CharacterRow, character.id)
            if father_known:
                row.father_id = character.father_id
            if mother_known:
                row.mother_id = character.mother_id

        for character_id, override in scenario.overrides.characters.items():
            session.add(
                CharacterStateRow(
                    character_id=character_id,
                    alive=override.alive,
                    location_id=override.location_id,
                    health=override.health,
                    current_activity=override.current_activity,
                )
            )

        for title_id, lore_title in lore_titles.items():
            if title_id in scenario.overrides.titles:
                holder_id = scenario.overrides.titles[title_id]
            else:
                holder_id = lore_title.initial_holder_character_id
            session.add(
                TitleHolderRow(
                    title_id=title_id,
                    holder_character_id=holder_id,
                    succession_law=lore_title.succession_law,
                )
            )

        for dragon_id, lore_dragon in lore_dragons.items():
            override = scenario.overrides.dragons.get(dragon_id)
            rider_id = lore_dragon.rider_character_id
            rider_override = scenario.overrides.characters.get(rider_id) if rider_id else None
            rider_location = (
                rider_override.location_id if rider_override and rider_override.alive else None
            )
            if override is None and rider_location is None:
                # no explicit state and no living, located rider to infer
                # one from — this dragon isn't part of the scenario yet,
                # same as a character absent from overrides.characters
                continue
            if override is not None:
                session.add(
                    DragonStateRow(
                        dragon_id=dragon_id,
                        alive=override.alive,
                        location_id=override.location_id
                        if override.location_id is not None
                        else rider_location,
                        health=override.health,
                        bond=override.bond,
                        experience=override.experience,
                        combat_power=override.combat_power,
                    )
                )
            else:
                session.add(
                    DragonStateRow(dragon_id=dragon_id, alive=True, location_id=rider_location)
                )

        for army in scenario.armies.armies:
            session.add(
                ArmyRow(
                    id=army.id,
                    owner_house_id=army.owner_house_id,
                    commander_character_id=army.commander_character_id,
                    location_id=army.location_id,
                    levies=army.levies,
                    men_at_arms=army.men_at_arms,
                    knights=army.knights,
                    archers=army.archers,
                    cavalry=army.cavalry,
                    mercenaries=army.mercenaries,
                )
            )

        session.flush()

        for claim in scenario.knowledge.claims:
            session.add(
                ClaimRow(
                    id=claim.id,
                    subject_id=claim.subject_id,
                    predicate=claim.predicate,
                    value=claim.value,
                    description=claim.description,
                )
            )
        session.flush()  # claims must exist before beliefs' FK on claim_id
        for belief in scenario.knowledge.beliefs:
            session.add(
                BeliefRow(
                    character_id=belief.character_id,
                    claim_id=belief.claim_id,
                    believed_value=belief.believed_value,
                    confidence=belief.confidence,
                    source=belief.source,
                )
            )

        for secret in scenario.secrets.secrets:
            session.add(
                SecretRow(
                    id=secret.id,
                    subject_id=secret.subject_id,
                    predicate=secret.predicate,
                    value=secret.value,
                    description=secret.description,
                )
            )

        for goal in scenario.goals.goals:
            session.add(
                GoalRow(
                    id=goal.id,
                    character_id=goal.character_id,
                    type=goal.type,
                    target_id=goal.target_id,
                    priority=goal.priority,
                    utility=goal.utility,
                )
            )

        if scenario.goals.goals:
            active_character_ids = sorted({g.character_id for g in scenario.goals.goals})
            schedule_next_strategic_tick(
                session,
                after=scenario.manifest.base_date,
                character_ids=active_character_ids,
            )

        indebted_or_earning_house_ids = sorted(
            house_id
            for house_id in lore_houses
            if (override := scenario.overrides.houses.get(house_id)) is not None
            and (override.monthly_income != 0.0 or override.monthly_expenses != 0.0)
        )
        if indebted_or_earning_house_ids:
            schedule_next_monthly_upkeep(
                session,
                after=scenario.manifest.base_date,
                house_ids=indebted_or_earning_house_ids,
            )

        session.flush()
        violations = check_invariants(session)
        if violations:
            session.rollback()
            raise ScenarioValidationError(
                [f"scenario produces an inconsistent starting world: {v}" for v in violations]
            )
        session.commit()

    return campaign_id


def _read_yaml(path: Path) -> object:
    return yaml.safe_load(path.read_text()) or {}


def _validate_scenario(
    scenario: Scenario,
    lore_characters: dict,
    lore_locations: dict,
    lore_titles: dict,
    lore_houses: dict,
    lore_dragons: dict,
) -> list[str]:
    errors: list[str] = []

    if scenario.manifest.player_character_id not in lore_characters:
        errors.append(
            f"scenario.yaml: unknown player_character_id "
            f"{scenario.manifest.player_character_id!r}"
        )
    elif scenario.manifest.player_character_id not in scenario.overrides.characters:
        errors.append(
            "scenario.yaml: player_character_id "
            f"{scenario.manifest.player_character_id!r} has no entry in overrides.characters"
        )

    for character_id, override in scenario.overrides.characters.items():
        if character_id not in lore_characters:
            errors.append(f"overrides.yaml: unknown character id {character_id!r}")
        if override.alive and override.location_id is None:
            errors.append(
                f"overrides.yaml: character {character_id!r} is alive but has no location_id"
            )
        if override.location_id is not None and override.location_id not in lore_locations:
            errors.append(
                f"overrides.yaml: character {character_id!r} has unknown "
                f"location_id {override.location_id!r}"
            )

    for title_id, holder_id in scenario.overrides.titles.items():
        if title_id not in lore_titles:
            errors.append(f"overrides.yaml: unknown title id {title_id!r}")
        if holder_id is not None and holder_id not in lore_characters:
            errors.append(
                f"overrides.yaml: title {title_id!r} has unknown holder {holder_id!r}"
            )

    for house_id in scenario.overrides.houses:
        if house_id not in lore_houses:
            errors.append(f"overrides.yaml: unknown house id {house_id!r}")

    for dragon_id, dragon_override in scenario.overrides.dragons.items():
        if dragon_id not in lore_dragons:
            errors.append(f"overrides.yaml: unknown dragon id {dragon_id!r}")
        location_id = dragon_override.location_id
        if location_id is not None and location_id not in lore_locations:
            errors.append(
                f"overrides.yaml: dragon {dragon_id!r} has unknown location_id {location_id!r}"
            )

    claim_ids: set[str] = set()
    for claim in scenario.knowledge.claims:
        if claim.id in claim_ids:
            errors.append(f"initial_knowledge.yaml: duplicate claim id {claim.id!r}")
        claim_ids.add(claim.id)
        if claim.subject_id not in lore_characters:
            errors.append(
                f"initial_knowledge.yaml: claim {claim.id!r} has unknown "
                f"subject_id {claim.subject_id!r}"
            )

    for belief in scenario.knowledge.beliefs:
        if belief.character_id not in lore_characters:
            errors.append(
                "initial_knowledge.yaml: belief has unknown "
                f"character_id {belief.character_id!r}"
            )
        if belief.claim_id not in claim_ids:
            errors.append(
                f"initial_knowledge.yaml: belief references unknown claim_id "
                f"{belief.claim_id!r}"
            )

    goal_ids: set[str] = set()
    for goal in scenario.goals.goals:
        if goal.id in goal_ids:
            errors.append(f"initial_goals.yaml: duplicate goal id {goal.id!r}")
        goal_ids.add(goal.id)
        if goal.character_id not in scenario.overrides.characters:
            errors.append(
                f"initial_goals.yaml: goal {goal.id!r} character_id "
                f"{goal.character_id!r} is not in overrides.characters"
            )
        if goal.type == "be_at":
            if goal.target_id is None:
                errors.append(f"initial_goals.yaml: goal {goal.id!r} type be_at needs target_id")
            elif goal.target_id not in lore_locations:
                errors.append(
                    f"initial_goals.yaml: goal {goal.id!r} has unknown target_id "
                    f"{goal.target_id!r}"
                )
        elif goal.type in ("improve_relationship", "eliminate_rival"):
            if goal.target_id is None:
                errors.append(
                    f"initial_goals.yaml: goal {goal.id!r} type {goal.type!r} needs target_id"
                )
            elif goal.target_id not in lore_characters:
                errors.append(
                    f"initial_goals.yaml: goal {goal.id!r} has unknown target_id "
                    f"{goal.target_id!r}"
                )
            elif goal.target_id == goal.character_id:
                errors.append(
                    f"initial_goals.yaml: goal {goal.id!r} targets its own character_id"
                )

    army_ids: set[str] = set()
    for army in scenario.armies.armies:
        if army.id in army_ids:
            errors.append(f"initial_armies.yaml: duplicate army id {army.id!r}")
        army_ids.add(army.id)
        if army.owner_house_id not in lore_houses:
            errors.append(
                f"initial_armies.yaml: army {army.id!r} has unknown "
                f"owner_house_id {army.owner_house_id!r}"
            )
        if army.location_id not in lore_locations:
            errors.append(
                f"initial_armies.yaml: army {army.id!r} has unknown "
                f"location_id {army.location_id!r}"
            )
        if (
            army.commander_character_id is not None
            and army.commander_character_id not in lore_characters
        ):
            errors.append(
                f"initial_armies.yaml: army {army.id!r} has unknown "
                f"commander_character_id {army.commander_character_id!r}"
            )

    secret_ids: set[str] = set()
    for secret in scenario.secrets.secrets:
        if secret.id in secret_ids:
            errors.append(f"initial_secrets.yaml: duplicate secret id {secret.id!r}")
        secret_ids.add(secret.id)
        if secret.subject_id not in lore_characters:
            errors.append(
                f"initial_secrets.yaml: secret {secret.id!r} has unknown "
                f"subject_id {secret.subject_id!r}"
            )

    return errors
