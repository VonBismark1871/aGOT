"""Read-only MCP query tools (docs/architecture.md §39, §82).

None of these open a `WorldTransaction` or write anything — that's the
structural guarantee that a query tool cannot mutate state (CLAUDE.md
rule 2). They return plain JSON-safe dicts, not ORM rows.

**Known limitation:** knowledge filtering (§14, §39, Implementation
Spec 011) only covers what `claims`/`character_beliefs` actually model —
right now that's whichever `(subject, predicate)` pairs a scenario seeds
a `ClaimRow` for (see `_apply_known_alive`). Everything else
`query_known_character`/`query_known_location` returns is still full
campaign state, not knowledge-filtered. Don't build player-facing secrecy
on a field this module doesn't explicitly filter.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from westeros_sim.application.services.knowledge import (
    get_belief,
    get_claim_by_subject_predicate,
)
from westeros_sim.domain.military.model import TROOP_TYPES
from westeros_sim.mcp.context import GameSession
from westeros_sim.persistence.models.activities import ActivityRow
from westeros_sim.persistence.models.campaign import CampaignRow
from westeros_sim.persistence.models.characters import CharacterRow, CharacterStateRow
from westeros_sim.persistence.models.intrigue import PlotParticipantRow, PlotRow
from westeros_sim.persistence.models.locations import LocationRow
from westeros_sim.persistence.models.military import ArmyRow
from westeros_sim.persistence.models.rumors import RumorRow
from westeros_sim.persistence.models.secrets import SecretKnowledgeRow, SecretRow
from westeros_sim.persistence.models.siege import SiegeRow
from westeros_sim.persistence.repositories.characters import get_character, get_character_state
from westeros_sim.persistence.repositories.locations import get_location


def observe_current_scene(game: GameSession) -> dict[str, Any]:
    """The in-game date, the player's location, and who else is there."""
    with Session(game.engine) as session:
        campaign = session.execute(select(CampaignRow)).scalar_one()
        player_state = _require_character_state(session, game.player_character_id)

        location = None
        others = []
        armies = []
        rumors = []
        if player_state.location_id is not None:
            location_row = get_location(session, player_state.location_id)
            location = _location_dict(location_row) if location_row else None
            others = _characters_at(
                session, player_state.location_id, exclude=game.player_character_id
            )
            armies = _armies_at(session, player_state.location_id)
            rumors = _rumors_at(session, player_state.location_id)

        return {
            "date": {
                "year": campaign.clock_year,
                "moon": campaign.clock_moon,
                "day": campaign.clock_day,
            },
            "location": location,
            "characters_present": others,
            "armies_present": armies,
            "rumors_present": rumors,
        }


def get_player_status(game: GameSession) -> dict[str, Any]:
    """The player character's own alive/location/health/activity."""
    with Session(game.engine) as session:
        character = get_character(session, game.player_character_id)
        state = _require_character_state(session, game.player_character_id)
        activity = None
        if state.current_activity is not None:
            activity_row = session.get(ActivityRow, state.current_activity)
            if activity_row is not None:
                activity = {
                    "type": activity_row.type,
                    "destination_id": activity_row.destination_location_id,
                    "status": activity_row.status,
                }
        return {
            "character_id": game.player_character_id,
            "name": character.name if character else game.player_character_id,
            "alive": state.alive,
            "location_id": state.location_id,
            "health": state.health,
            "activity": activity,
        }


def query_known_character(game: GameSession, character_id: str) -> dict[str, Any]:
    with Session(game.engine) as session:
        character = get_character(session, character_id)
        if character is None:
            raise ValueError(f"unknown character: {character_id!r}")
        state = get_character_state(session, character_id)
        return {
            "id": character.id,
            "name": character.name,
            "sex": character.sex,
            "alive": _known_alive(session, game.player_character_id, character_id, state),
            "location_id": state.location_id if state else None,
            "health": state.health if state else None,
            "held_by_house_id": state.held_by_house_id if state else None,
            "father_id": character.father_id,
            "mother_id": character.mother_id,
        }


def _known_alive(
    session: Session, believer_id: str, subject_id: str, state: CharacterStateRow | None
) -> bool | None:
    """`state.alive` filtered through `believer_id`'s belief, if the
    world bothered to model one (§14, Spec 011). No claim exists for most
    characters yet, so this falls back to the true value — see the
    module-level "Known limitation" note."""
    claim = get_claim_by_subject_predicate(session, subject_id, "alive")
    if claim is None:
        return state.alive if state else None
    belief = get_belief(session, believer_id, claim.id)
    if belief is None:
        return None  # believer_id has no information about this claim at all
    return belief.believed_value


def query_known_location(game: GameSession, location_id: str) -> dict[str, Any]:
    with Session(game.engine) as session:
        location = get_location(session, location_id)
        if location is None:
            raise ValueError(f"unknown location: {location_id!r}")
        result = _location_dict(location)
        result["armies_present"] = _armies_at(session, location_id)
        result["rumors_present"] = _rumors_at(session, location_id)
        return result


def query_known_army(game: GameSession, army_id: str) -> dict[str, Any]:
    """An army's own composition/morale/supply/fatigue/cohesion — armies
    aren't knowledge-filtered the way character `alive` is (§14): an
    army visibly at a location is not a secret from anyone standing
    there, same reasoning as `characters_present`/`armies_present`."""
    with Session(game.engine) as session:
        army = session.get(ArmyRow, army_id)
        if army is None:
            raise ValueError(f"unknown army: {army_id!r}")
        return _army_dict(army)


def query_known_plot(game: GameSession, plot_id: str) -> dict[str, Any]:
    """A plot's own status/progress/secrecy — visible to its sponsor or
    participants at any time (§19: `Secret` is separate from `knowledge`,
    and Claude never gets a list of every plot; this is the one
    exception, since the player was the one who started it or was
    recruited into it, not a leak of someone else's secret). The
    *target* of a plot can also see it, but only once it's no longer
    `"active"` — an ongoing plot against the player stays hidden (an NPC
    plotting your death isn't information you'd have), but a resolved
    one (exposed, succeeded, or failed) is exactly the kind of thing
    you'd learn about afterward. Use `query_known_threats` to find a
    resolved plot's id without already knowing it."""
    with Session(game.engine) as session:
        plot = session.get(PlotRow, plot_id)
        if plot is None:
            raise ValueError(f"unknown plot: {plot_id!r}")
        participant_ids = {
            row.character_id
            for row in session.execute(
                select(PlotParticipantRow).where(PlotParticipantRow.plot_id == plot_id)
            ).scalars()
        }
        is_sponsor_or_participant = (
            game.player_character_id == plot.sponsor_id
            or game.player_character_id in participant_ids
        )
        is_resolved_target = (
            game.player_character_id == plot.target_id and plot.status != "active"
        )
        if not is_sponsor_or_participant and not is_resolved_target:
            raise ValueError(f"unknown plot: {plot_id!r}")
        return {
            "id": plot.id,
            "type": plot.type,
            "sponsor_id": plot.sponsor_id,
            "target_id": plot.target_id,
            "participant_ids": sorted(participant_ids),
            "secrecy": plot.secrecy,
            "progress": plot.progress,
            "resources": plot.resources,
            "status": plot.status,
        }


def query_known_threats(game: GameSession) -> list[dict[str, Any]]:
    """Every *resolved* plot that targeted the player character — exposed,
    succeeded, or failed. An `"active"` plot against the player never
    appears here or anywhere else; there is no way to see a threat still
    in progress, only ones that have already played out."""
    with Session(game.engine) as session:
        stmt = select(PlotRow).where(
            PlotRow.target_id == game.player_character_id, PlotRow.status != "active"
        )
        return [
            {
                "id": plot.id,
                "type": plot.type,
                "sponsor_id": plot.sponsor_id,
                "status": plot.status,
            }
            for plot in session.execute(stmt).scalars().all()
        ]


def query_known_secret(game: GameSession, secret_id: str) -> dict[str, Any]:
    """A secret's truth — but only if the player character has actually
    learned it (via a succeeded `discover_secret` espionage mission).
    There is no way to list what secrets exist or look one up cold (§19:
    "Claude не получает список всех secrets. Engine получает.") — asking
    about a secret the player doesn't hold `SecretKnowledge` of raises
    the same error as asking about one that doesn't exist."""
    with Session(game.engine) as session:
        secret = session.get(SecretRow, secret_id)
        knowledge = session.get(SecretKnowledgeRow, (secret_id, game.player_character_id))
        if secret is None or knowledge is None:
            raise ValueError(f"unknown secret: {secret_id!r}")
        return {
            "id": secret.id,
            "subject_id": secret.subject_id,
            "predicate": secret.predicate,
            "value": secret.value,
            "description": secret.description,
            "confidence": knowledge.confidence,
            "source": knowledge.source,
        }


def query_known_rumors_at(game: GameSession, location_id: str) -> list[dict[str, Any]]:
    """Every rumor currently circulating at a location — public to
    anyone there, same reasoning as `armies_present` (§16's rumors
    aren't a secret the way `Secret`/`SecretKnowledge` are)."""
    with Session(game.engine) as session:
        if session.get(LocationRow, location_id) is None:
            raise ValueError(f"unknown location: {location_id!r}")
        return _rumors_at(session, location_id)


def query_known_siege(game: GameSession, siege_id: str) -> dict[str, Any]:
    """A siege's own progress/status — a siege isn't a secret the way a
    plot is (§37's secrecy is deliberately not reused here: an army
    camped outside your walls is visible to everyone, not hidden the way
    a conspiracy is), so there's no participant/target access check the
    way `query_known_plot` has."""
    with Session(game.engine) as session:
        siege = session.get(SiegeRow, siege_id)
        if siege is None:
            raise ValueError(f"unknown siege: {siege_id!r}")
        return {
            "id": siege.id,
            "army_id": siege.army_id,
            "location_id": siege.location_id,
            "besieger_house_id": siege.besieger_house_id,
            "progress": siege.progress,
            "status": siege.status,
        }


def _require_character_state(session: Session, character_id: str) -> CharacterStateRow:
    state = get_character_state(session, character_id)
    if state is None:
        raise ValueError(f"{character_id!r} has no campaign state (not in play)")
    return state


def _location_dict(location: LocationRow) -> dict[str, Any]:
    return {
        "id": location.id,
        "name": location.name,
        "type": location.type,
        "region": location.region,
        "controlling_house_id": location.controlling_house_id,
    }


def _characters_at(session: Session, location_id: str, *, exclude: str) -> list[dict[str, Any]]:
    stmt = (
        select(CharacterRow, CharacterStateRow)
        .join(CharacterStateRow, CharacterStateRow.character_id == CharacterRow.id)
        .where(CharacterStateRow.location_id == location_id, CharacterStateRow.alive.is_(True))
    )
    results = []
    for character, _state in session.execute(stmt).all():
        if character.id == exclude:
            continue
        results.append({"id": character.id, "name": character.name})
    return results


def _armies_at(session: Session, location_id: str) -> list[dict[str, Any]]:
    stmt = select(ArmyRow).where(ArmyRow.location_id == location_id)
    return [_army_dict(army) for army in session.execute(stmt).scalars().all()]


def _army_dict(army: ArmyRow) -> dict[str, Any]:
    return {
        "id": army.id,
        "owner_house_id": army.owner_house_id,
        "commander_character_id": army.commander_character_id,
        "location_id": army.location_id,
        "destination_id": army.destination_id,
        "composition": {troop_type: getattr(army, troop_type) for troop_type in TROOP_TYPES},
        "morale": army.morale,
        "supplies": army.supplies,
        "fatigue": army.fatigue,
        "cohesion": army.cohesion,
    }


def _rumors_at(session: Session, location_id: str) -> list[dict[str, Any]]:
    stmt = select(RumorRow).where(RumorRow.location_id == location_id)
    return [
        {
            "id": rumor.id,
            "subject_id": rumor.subject_id,
            "predicate": rumor.predicate,
            "value": rumor.value,
            "confidence": rumor.confidence,
            "distortion": rumor.distortion,
        }
        for rumor in session.execute(stmt).scalars().all()
    ]
