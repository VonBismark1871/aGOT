"""Starting a spy mission (docs/architecture.md §38, Implementation Spec
019). `start_spy_mission` is the only way a `SpyMissionRow` is created.
Advancing an existing mission tick by tick, and applying whatever its
objective actually reveals or does on success, is `simulation.
espionage`'s job — the same split `application.services.intrigue`/
`simulation.intrigue` use.
"""

from __future__ import annotations

import uuid

from westeros_sim.domain.errors import PreconditionError
from westeros_sim.domain.espionage.model import SUPPORTED_OBJECTIVES
from westeros_sim.domain.events import Event
from westeros_sim.persistence.clock import SqlAlchemyWorldClock
from westeros_sim.persistence.models.characters import CharacterStateRow
from westeros_sim.persistence.models.espionage import SpyMissionRow
from westeros_sim.persistence.models.locations import LocationRow
from westeros_sim.persistence.models.military import ArmyRow
from westeros_sim.persistence.models.secrets import SecretRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction

BASE_SECRECY = 0.7
BASE_RISK = 0.4
"""No per-agent skill system exists yet (§38 doesn't specify one) — every
mission starts at the same flat secrecy/risk until one does."""


def get_mission(tx: SqlAlchemyWorldTransaction, mission_id: str) -> SpyMissionRow | None:
    return tx.session.get(SpyMissionRow, mission_id)


def start_spy_mission(
    tx: SqlAlchemyWorldTransaction,
    *,
    mission_id: str,
    sponsor_id: str,
    agent_id: str,
    objective: str,
    target_id: str,
    rumor_subject_id: str | None = None,
    rumor_predicate: str | None = None,
    rumor_value: bool | None = None,
) -> Event:
    session = tx.session
    if objective not in SUPPORTED_OBJECTIVES:
        raise PreconditionError(
            f"objective {objective!r} isn't supported yet "
            f"(supported: {', '.join(SUPPORTED_OBJECTIVES)})"
        )
    if sponsor_id == agent_id:
        raise PreconditionError("a character cannot spy for themselves as their own agent")

    sponsor_state = session.get(CharacterStateRow, sponsor_id)
    if sponsor_state is None or not sponsor_state.alive:
        raise PreconditionError(f"{sponsor_id!r} cannot sponsor a mission: not alive or unknown")
    agent_state = session.get(CharacterStateRow, agent_id)
    if agent_state is None or not agent_state.alive:
        raise PreconditionError(f"{agent_id!r} cannot act as an agent: not alive or unknown")
    if session.get(SpyMissionRow, mission_id) is not None:
        raise PreconditionError(f"mission {mission_id!r} already exists")

    if objective in ("discover_army", "sabotage"):
        if session.get(ArmyRow, target_id) is None:
            raise PreconditionError(f"unknown army {target_id!r}")
    elif objective == "discover_secret":
        if session.get(SecretRow, target_id) is None:
            raise PreconditionError(f"unknown secret {target_id!r}")
    elif objective == "observe_person":
        target_state = session.get(CharacterStateRow, target_id)
        if target_state is None:
            raise PreconditionError(f"unknown character {target_id!r}")
    elif objective == "spread_rumor":
        if session.get(LocationRow, target_id) is None:
            raise PreconditionError(f"unknown location {target_id!r}")
        if rumor_subject_id is None or rumor_predicate is None or rumor_value is None:
            raise PreconditionError(
                "spread_rumor needs rumor_subject_id, rumor_predicate, and rumor_value"
            )

    clock = SqlAlchemyWorldClock(session)
    session.add(
        SpyMissionRow(
            id=mission_id,
            sponsor_id=sponsor_id,
            agent_id=agent_id,
            target_id=target_id,
            objective=objective,
            progress=0.0,
            secrecy=BASE_SECRECY,
            risk=BASE_RISK,
            status="active",
            rumor_subject_id=rumor_subject_id,
            rumor_predicate=rumor_predicate,
            rumor_value=rumor_value,
        )
    )

    return Event(
        id=f"evt_{uuid.uuid4().hex}",
        type="spy_mission_started",
        occurred_on=clock.current_date,
        actor_ids=(sponsor_id, agent_id),
        payload={"mission_id": mission_id, "objective": objective, "target_id": target_id},
    )
