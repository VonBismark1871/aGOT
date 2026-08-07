"""Progressing an active spy mission by one tick (docs/architecture.md
§38, Implementation Spec 019) — the espionage analogue of `simulation.
intrigue`'s plot tick. Unlike a plot, a mission has no separate final
roll: reaching full progress without exposure *is* success, and success
immediately applies whatever the mission's `objective` reveals or does —
"Информация становится gameplay resource" (§38), delivered straight in
the completion event's payload.

Exposure carries its own consequence here that a plot's doesn't: if the
mission can be tied to a house (the target's own, or an army's owner),
the agent risks capture (reusing `character_state.held_by_house_id`,
Spec 017's diplomatic-hostage field, for the same "in someone else's
custody" state) — checked against the mission's `risk`, separately from
whether the mission itself was exposed.
"""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from westeros_sim.application.services.rumors import create_rumor
from westeros_sim.application.services.secrets import get_secret, record_secret_knowledge
from westeros_sim.domain.espionage.advance import advance_mission
from westeros_sim.domain.events import Event
from westeros_sim.domain.military.model import TROOP_TYPES
from westeros_sim.domain.time import GameDate
from westeros_sim.persistence.models.characters import CharacterRow, CharacterStateRow
from westeros_sim.persistence.models.espionage import SpyMissionRow
from westeros_sim.persistence.models.military import ArmyRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction
from westeros_sim.simulation.rumors import schedule_next_rumor_spread_tick
from westeros_sim.simulation.scheduler import schedule_event

MISSION_TICK_INTERVAL_DAYS = 4
SABOTAGE_SUPPLY_LOSS = 0.3
SABOTAGE_MORALE_LOSS = 0.15
RUMOR_BASE_CONFIDENCE = 0.7
RUMOR_BASE_DISTORTION = 0.3
"""No per-agent skill affects how convincing a spread rumor is yet — a
flat baseline until one does, same convention as `BASE_SECRECY`/
`BASE_RISK` in `application.services.espionage`."""


def schedule_next_mission_tick(session: Session, *, after: GameDate, mission_id: str) -> None:
    schedule_event(
        session,
        id=f"missiontick_{uuid.uuid4().hex}",
        execute_at=after.add_days(MISSION_TICK_INTERVAL_DAYS),
        type="mission_tick",
        payload={"mission_id": mission_id},
    )


def run_mission_tick(
    tx: SqlAlchemyWorldTransaction,
    mission_id: str,
    *,
    exposure_roll: float,
    capture_roll: float,
    occurred_on: GameDate,
) -> list[Event]:
    """Returns every event created. Caller is responsible for appending
    them and for calling `schedule_next_mission_tick` again if the
    mission's `status` is still `"active"` afterward."""
    session = tx.session
    mission = session.get(SpyMissionRow, mission_id)
    if mission is None or mission.status != "active":  # pragma: no cover - defensive
        return []

    result = advance_mission(
        secrecy=mission.secrecy, progress=mission.progress, random_roll=exposure_roll
    )
    mission.progress = result.new_progress

    if result.exposed:
        mission.status = "exposed"
        events = [
            Event(
                id=f"evt_{uuid.uuid4().hex}",
                type="spy_mission_exposed",
                occurred_on=occurred_on,
                actor_ids=(mission.sponsor_id, mission.agent_id),
                payload={"mission_id": mission_id},
            )
        ]
        capturing_house_id = _resolve_capturing_house(session, mission)
        if (
            capturing_house_id is not None
            and mission.risk > 0.0
            and capture_roll < mission.risk
        ):
            agent_state = session.get(CharacterStateRow, mission.agent_id)
            agent_state.held_by_house_id = capturing_house_id
            events.append(
                Event(
                    id=f"evt_{uuid.uuid4().hex}",
                    type="spy_captured",
                    occurred_on=occurred_on,
                    actor_ids=(mission.agent_id,),
                    payload={"mission_id": mission_id, "held_by_house_id": capturing_house_id},
                )
            )
        return events

    if not result.completed:
        return []

    mission.status = "succeeded"
    return _apply_mission_success(tx, mission, occurred_on=occurred_on)


def _resolve_capturing_house(session: Session, mission: SpyMissionRow) -> str | None:
    if mission.objective == "observe_person":
        character = session.get(CharacterRow, mission.target_id)
        return character.house_id if character else None
    if mission.objective in ("discover_army", "sabotage"):
        army = session.get(ArmyRow, mission.target_id)
        return army.owner_house_id if army else None
    return None


def _apply_mission_success(
    tx: SqlAlchemyWorldTransaction, mission: SpyMissionRow, *, occurred_on: GameDate
) -> list[Event]:
    session = tx.session
    result_payload: dict[str, object]

    if mission.objective == "discover_secret":
        secret = get_secret(tx, mission.target_id)
        record_secret_knowledge(
            tx,
            secret_id=mission.target_id,
            character_id=mission.sponsor_id,
            confidence=0.9,
            source=f"espionage:{mission.id}",
        )
        result_payload = {
            "secret_id": secret.id,
            "subject_id": secret.subject_id,
            "predicate": secret.predicate,
            "value": secret.value,
        }
    elif mission.objective == "observe_person":
        state = session.get(CharacterStateRow, mission.target_id)
        result_payload = {
            "character_id": mission.target_id,
            "alive": state.alive,
            "location_id": state.location_id,
            "health": state.health,
        }
    elif mission.objective == "discover_army":
        army = session.get(ArmyRow, mission.target_id)
        result_payload = {
            "army_id": army.id,
            "location_id": army.location_id,
            "composition": {t: getattr(army, t) for t in TROOP_TYPES},
            "morale": army.morale,
        }
    elif mission.objective == "sabotage":
        army = session.get(ArmyRow, mission.target_id)
        army.supplies = max(0.0, army.supplies - SABOTAGE_SUPPLY_LOSS)
        army.morale = max(0.0, army.morale - SABOTAGE_MORALE_LOSS)
        result_payload = {
            "army_id": army.id, "supplies": army.supplies, "morale": army.morale,
        }
    else:  # spread_rumor
        rumor = create_rumor(
            tx,
            rumor_id=f"rumor_{uuid.uuid4().hex}",
            subject_id=mission.rumor_subject_id,  # type: ignore[arg-type]
            predicate=mission.rumor_predicate,  # type: ignore[arg-type]
            value=mission.rumor_value,  # type: ignore[arg-type]
            source=f"espionage:{mission.id}",
            confidence=RUMOR_BASE_CONFIDENCE,
            distortion=RUMOR_BASE_DISTORTION,
            location_id=mission.target_id,
        )
        # the rumor starts spreading hop by hop from here on its own
        # (Implementation Spec 024) — no player action needed
        schedule_next_rumor_spread_tick(session, after=occurred_on, rumor_id=rumor.id)
        result_payload = {"rumor_id": rumor.id, "location_id": rumor.location_id}

    return [
        Event(
            id=f"evt_{uuid.uuid4().hex}",
            type="spy_mission_succeeded",
            occurred_on=occurred_on,
            actor_ids=(mission.sponsor_id, mission.agent_id),
            payload={"mission_id": mission.id, "objective": mission.objective, **result_payload},
        )
    ]
