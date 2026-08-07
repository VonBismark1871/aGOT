"""The invariant checker (docs/architecture.md §69-§70).

Run inside `SqlAlchemyWorldTransaction.commit` before the transaction is
allowed to land: if it returns any violations, the transaction is rolled
back and `InvariantViolationError` is raised instead of committing. Some
of these are also enforced structurally by foreign keys; the checks here
exist for invariants a `CHECK`/`FOREIGN KEY` constraint can't express, and
to fail loudly with a readable message when they would be violated.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from westeros_sim.domain.military import TROOP_TYPES
from westeros_sim.domain.relationships import MAX_VALUE, MIN_VALUE, RELATIONSHIP_DIMENSIONS
from westeros_sim.persistence.models.campaign import CampaignRow
from westeros_sim.persistence.models.characters import CharacterRow, CharacterStateRow
from westeros_sim.persistence.models.dragons import DragonStateRow
from westeros_sim.persistence.models.espionage import SpyMissionRow
from westeros_sim.persistence.models.events import EventRow
from westeros_sim.persistence.models.goals import GoalRow
from westeros_sim.persistence.models.houses import HouseTreasuryRow
from westeros_sim.persistence.models.intrigue import PlotRow
from westeros_sim.persistence.models.knowledge import BeliefRow
from westeros_sim.persistence.models.marriages import MarriageRow
from westeros_sim.persistence.models.memory import MemoryRow
from westeros_sim.persistence.models.military import ArmyRow
from westeros_sim.persistence.models.relationships import RelationshipRow
from westeros_sim.persistence.models.rumors import RumorRow
from westeros_sim.persistence.models.secrets import SecretKnowledgeRow
from westeros_sim.persistence.models.siege import SiegeRow
from westeros_sim.persistence.models.titles import TitleHolderRow


def check_invariants(session: Session) -> list[str]:
    """Return every violated invariant as a human-readable string.
    An empty list means the world is consistent."""
    violations: list[str] = []
    violations.extend(_check_world_revision(session))
    violations.extend(_check_alive_characters_have_location(session))
    violations.extend(_check_event_actors_exist(session))
    violations.extend(_check_title_holders_are_alive(session))
    violations.extend(_check_relationship_values_in_range(session))
    violations.extend(_check_goal_values_in_range(session))
    violations.extend(_check_belief_confidence_in_range(session))
    violations.extend(_check_memory_values_in_range(session))
    violations.extend(_check_treasury_gold_non_negative(session))
    violations.extend(_check_army_values_in_range(session))
    violations.extend(_check_army_troop_counts_non_negative(session))
    violations.extend(_check_alive_dragons_have_location(session))
    violations.extend(_check_dragon_state_values_in_range(session))
    violations.extend(_check_marriages_are_well_formed(session))
    violations.extend(_check_plot_values_in_range(session))
    violations.extend(_check_spy_mission_values_in_range(session))
    violations.extend(_check_secret_knowledge_confidence_in_range(session))
    violations.extend(_check_rumor_values_in_range(session))
    violations.extend(_check_siege_values_in_range(session))
    violations.extend(_check_characters_are_not_their_own_parent(session))
    return violations


def _check_world_revision(session: Session) -> list[str]:
    campaign = session.execute(select(CampaignRow)).scalar_one()
    if campaign.world_revision < 0:
        return [f"campaign world_revision is negative: {campaign.world_revision}"]
    return []


def _check_alive_characters_have_location(session: Session) -> list[str]:
    violations = []
    for state in session.execute(select(CharacterStateRow)).scalars():
        if state.alive and state.location_id is None:
            violations.append(
                f"character {state.character_id} is alive but has no location"
            )
    return violations


def _check_event_actors_exist(session: Session) -> list[str]:
    known_ids = set(session.execute(select(CharacterRow.id)).scalars().all())
    violations = []
    for event in session.execute(select(EventRow)).scalars():
        for actor_id in event.actor_ids:
            if actor_id not in known_ids:
                violations.append(
                    f"event {event.id} references unknown actor {actor_id!r}"
                )
    return violations


def _check_title_holders_are_alive(session: Session) -> list[str]:
    violations = []
    for holder in session.execute(select(TitleHolderRow)).scalars():
        if holder.holder_character_id is None:
            continue
        state = session.get(CharacterStateRow, holder.holder_character_id)
        if state is None or not state.alive:
            violations.append(
                f"title {holder.title_id} is held by "
                f"{holder.holder_character_id!r}, who is not alive"
            )
    return violations


def _check_relationship_values_in_range(session: Session) -> list[str]:
    violations = []
    for relationship in session.execute(select(RelationshipRow)).scalars():
        for dimension in RELATIONSHIP_DIMENSIONS:
            value = getattr(relationship, dimension)
            if not MIN_VALUE <= value <= MAX_VALUE:
                violations.append(
                    f"relationship {relationship.subject_id}->{relationship.object_id} "
                    f"{dimension}={value} is outside [{MIN_VALUE}, {MAX_VALUE}]"
                )
    return violations


def _check_goal_values_in_range(session: Session) -> list[str]:
    violations = []
    for goal in session.execute(select(GoalRow)).scalars():
        for field_name in ("priority", "utility", "progress"):
            value = getattr(goal, field_name)
            if not 0.0 <= value <= 1.0:
                violations.append(f"goal {goal.id} {field_name}={value} is outside [0.0, 1.0]")
    return violations


def _check_belief_confidence_in_range(session: Session) -> list[str]:
    violations = []
    for belief in session.execute(select(BeliefRow)).scalars():
        if not 0.0 <= belief.confidence <= 1.0:
            violations.append(
                f"belief ({belief.character_id}, {belief.claim_id}) "
                f"confidence={belief.confidence} is outside [0.0, 1.0]"
            )
    return violations


def _check_memory_values_in_range(session: Session) -> list[str]:
    violations = []
    for memory in session.execute(select(MemoryRow)).scalars():
        for field_name, bounds in (
            ("salience", (0.0, 1.0)),
            ("valence", (-1.0, 1.0)),
            ("confidence", (0.0, 1.0)),
        ):
            value = getattr(memory, field_name)
            if not bounds[0] <= value <= bounds[1]:
                violations.append(
                    f"memory {memory.id} {field_name}={value} is outside {bounds}"
                )
    return violations


def _check_treasury_gold_non_negative(session: Session) -> list[str]:
    violations = []
    for treasury in session.execute(select(HouseTreasuryRow)).scalars():
        if treasury.gold < 0:
            violations.append(f"house {treasury.house_id} treasury is negative: {treasury.gold}")
    return violations


def _check_army_values_in_range(session: Session) -> list[str]:
    violations = []
    for army in session.execute(select(ArmyRow)).scalars():
        for field_name, bounds in (
            ("morale", (0.0, 1.0)),
            ("supplies", (0.0, 1.0)),
            ("fatigue", (0.0, 1.0)),
            ("cohesion", (0.0, 1.0)),
        ):
            value = getattr(army, field_name)
            if not bounds[0] <= value <= bounds[1]:
                violations.append(f"army {army.id} {field_name}={value} is outside {bounds}")
    return violations


def _check_army_troop_counts_non_negative(session: Session) -> list[str]:
    violations = []
    for army in session.execute(select(ArmyRow)).scalars():
        for troop_type in TROOP_TYPES:
            count = getattr(army, troop_type)
            if count < 0:
                violations.append(f"army {army.id} {troop_type}={count} is negative")
    return violations


def _check_alive_dragons_have_location(session: Session) -> list[str]:
    violations = []
    for state in session.execute(select(DragonStateRow)).scalars():
        if state.alive and state.location_id is None:
            violations.append(f"dragon {state.dragon_id} is alive but has no location")
    return violations


def _check_marriages_are_well_formed(session: Session) -> list[str]:
    violations = []
    married_to: dict[str, str] = {}
    for marriage in session.execute(select(MarriageRow)).scalars():
        if marriage.spouse_a_id == marriage.spouse_b_id:
            violations.append(f"marriage {marriage.id} has the same character on both sides")
        if marriage.status not in ("married", "betrothed"):
            violations.append(f"marriage {marriage.id} has unknown status {marriage.status!r}")
        if marriage.status != "married":
            continue
        for spouse_id in (marriage.spouse_a_id, marriage.spouse_b_id):
            if spouse_id in married_to and married_to[spouse_id] != marriage.id:
                violations.append(f"character {spouse_id} is married in more than one union")
            married_to[spouse_id] = marriage.id
    return violations


def _check_plot_values_in_range(session: Session) -> list[str]:
    violations = []
    for plot in session.execute(select(PlotRow)).scalars():
        for field_name in ("secrecy", "progress"):
            value = getattr(plot, field_name)
            if not 0.0 <= value <= 1.0:
                violations.append(f"plot {plot.id} {field_name}={value} is outside [0.0, 1.0]")
        if plot.resources < 0:
            violations.append(f"plot {plot.id} resources={plot.resources} is negative")
        if plot.status not in ("active", "exposed", "succeeded", "failed"):
            violations.append(f"plot {plot.id} has unknown status {plot.status!r}")
        if plot.sponsor_id == plot.target_id:
            violations.append(f"plot {plot.id} has the same character as sponsor and target")
    return violations


def _check_spy_mission_values_in_range(session: Session) -> list[str]:
    violations = []
    for mission in session.execute(select(SpyMissionRow)).scalars():
        for field_name in ("secrecy", "progress", "risk"):
            value = getattr(mission, field_name)
            if not 0.0 <= value <= 1.0:
                violations.append(
                    f"spy mission {mission.id} {field_name}={value} is outside [0.0, 1.0]"
                )
        if mission.status not in ("active", "exposed", "succeeded"):
            violations.append(f"spy mission {mission.id} has unknown status {mission.status!r}")
        if mission.sponsor_id == mission.agent_id:
            violations.append(f"spy mission {mission.id} has the same sponsor and agent")
    return violations


def _check_secret_knowledge_confidence_in_range(session: Session) -> list[str]:
    violations = []
    for knowledge in session.execute(select(SecretKnowledgeRow)).scalars():
        if not 0.0 <= knowledge.confidence <= 1.0:
            violations.append(
                f"secret_knowledge ({knowledge.character_id}, {knowledge.secret_id}) "
                f"confidence={knowledge.confidence} is outside [0.0, 1.0]"
            )
    return violations


def _check_rumor_values_in_range(session: Session) -> list[str]:
    violations = []
    for rumor in session.execute(select(RumorRow)).scalars():
        for field_name in ("confidence", "distortion"):
            value = getattr(rumor, field_name)
            if not 0.0 <= value <= 1.0:
                violations.append(f"rumor {rumor.id} {field_name}={value} is outside [0.0, 1.0]")
    return violations


def _check_siege_values_in_range(session: Session) -> list[str]:
    violations = []
    active_locations: dict[str, str] = {}
    for siege in session.execute(select(SiegeRow)).scalars():
        if not 0.0 <= siege.progress <= 1.0:
            violations.append(f"siege {siege.id} progress={siege.progress} is outside [0.0, 1.0]")
        if siege.status not in ("active", "succeeded", "broken", "lifted"):
            violations.append(f"siege {siege.id} has unknown status {siege.status!r}")
        if siege.status != "active":
            continue
        previous_siege_id = active_locations.get(siege.location_id)
        if previous_siege_id is not None and previous_siege_id != siege.id:
            violations.append(f"location {siege.location_id} has more than one active siege")
        active_locations[siege.location_id] = siege.id
    return violations


def _check_characters_are_not_their_own_parent(session: Session) -> list[str]:
    violations = []
    for character in session.execute(select(CharacterRow)).scalars():
        if character.father_id == character.id or character.mother_id == character.id:
            violations.append(f"character {character.id} is recorded as their own parent")
    return violations


def _check_dragon_state_values_in_range(session: Session) -> list[str]:
    violations = []
    for state in session.execute(select(DragonStateRow)).scalars():
        for field_name in ("health", "bond", "experience"):
            value = getattr(state, field_name)
            if not 0.0 <= value <= 1.0:
                violations.append(
                    f"dragon {state.dragon_id} {field_name}={value} is outside [0.0, 1.0]"
                )
    return violations
