"""Army/dragon reads, raising an army, army movement, and applying a
battle's outcome (docs/architecture.md §34-§36, Implementation Spec
016).

`resolve_battle_between_armies` is the one place a battle's domain-level
result (`domain.military.battle.resolve_battle`) actually changes
`armies`/`dragon_state` rows — formulas live in `domain.military`,
mutation lives here, the same split every other system in this codebase
follows. `battle_random_roll` and `dragon_wound_rolls` are drawn from
`SimulationRNG`'s `"battle"` stream by the caller (a `CommandHandler`,
per CLAUDE.md rule 7) — nothing in this module touches the RNG directly.
"""

from __future__ import annotations

import math
import uuid
from collections.abc import Mapping

from sqlalchemy import select
from sqlalchemy.orm import Session

from westeros_sim.domain.errors import PreconditionError
from westeros_sim.domain.events import Event
from westeros_sim.domain.military.battle import (
    BattleResult,
    resolve_battle,
    resolve_commander_capture,
)
from westeros_sim.domain.military.dragons import Dragon, apply_battle_wound, combat_power_bonus
from westeros_sim.domain.military.model import TROOP_TYPES, ArmyComposition, effective_power
from westeros_sim.domain.military.supply import (
    consume_supplies,
    gain_fatigue,
    starvation_morale_penalty,
)
from westeros_sim.domain.movement.routes import RouteEdge, RouteGraph
from westeros_sim.domain.time import GameDate
from westeros_sim.persistence.clock import SqlAlchemyWorldClock
from westeros_sim.persistence.models.characters import CharacterStateRow
from westeros_sim.persistence.models.dragons import DragonRow, DragonStateRow
from westeros_sim.persistence.models.locations import LocationRow
from westeros_sim.persistence.models.military import ArmyRow
from westeros_sim.persistence.models.routes import RouteRow
from westeros_sim.persistence.models.siege import SiegeRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction
from westeros_sim.simulation.scheduler import schedule_event

ARMY_ALLOWED_MODES = ("horse", "ship")
"""An army marches or sails; it cannot fly by dragon (§34's `Army` has no
`mobility` field the way a dragon does) — see `domain.movement.routes`'s
`allowed_modes` filter."""


def get_army(tx: SqlAlchemyWorldTransaction, army_id: str) -> ArmyRow | None:
    return tx.session.get(ArmyRow, army_id)


def list_armies_at_location(tx: SqlAlchemyWorldTransaction, location_id: str) -> list[ArmyRow]:
    stmt = select(ArmyRow).where(ArmyRow.location_id == location_id)
    return list(tx.session.execute(stmt).scalars().all())


def load_dragon(tx: SqlAlchemyWorldTransaction, dragon_id: str) -> Dragon | None:
    """The domain `Dragon` (identity + mutable state collapsed into one
    value) that `domain.military.dragons.combat_power_bonus` and
    `apply_battle_wound` operate on."""
    session = tx.session
    row = session.get(DragonRow, dragon_id)
    state = session.get(DragonStateRow, dragon_id)
    if row is None or state is None:
        return None
    return Dragon(
        id=row.id,
        name=row.name,
        rider_character_id=row.rider_character_id,
        combat_power=state.combat_power,
        health=state.health,
        bond=state.bond,
        experience=state.experience,
    )


def raise_army(
    tx: SqlAlchemyWorldTransaction,
    *,
    army_id: str,
    owner_house_id: str,
    commander_character_id: str | None,
    location_id: str,
    composition: ArmyComposition,
) -> Event:
    session = tx.session
    if session.get(LocationRow, location_id) is None:
        raise PreconditionError(f"unknown location {location_id!r}")
    if composition.total_manpower() <= 0:
        raise PreconditionError("an army must have at least one soldier")
    if session.get(ArmyRow, army_id) is not None:
        raise PreconditionError(f"army {army_id!r} already exists")

    session.add(
        ArmyRow(
            id=army_id,
            owner_house_id=owner_house_id,
            commander_character_id=commander_character_id,
            location_id=location_id,
            **composition.model_dump(),
        )
    )

    clock = SqlAlchemyWorldClock(session)
    return Event(
        id=f"evt_{uuid.uuid4().hex}",
        type="army_raised",
        occurred_on=clock.current_date,
        actor_ids=(commander_character_id,) if commander_character_id else (),
        location_id=location_id,
        payload={
            "army_id": army_id,
            "owner_house_id": owner_house_id,
            **composition.model_dump(),
        },
    )


def start_army_movement(
    tx: SqlAlchemyWorldTransaction, *, army_id: str, destination_id: str
) -> Event:
    """Marching away from an active siege lifts it (§34-§36, Spec 022):
    there's no separate `lift_siege` command — you break a siege the same
    way real armies do, by leaving. The `SiegeRow` is marked `"lifted"`
    rather than deleted, same historical-record convention every other
    resolvable row here follows."""
    session = tx.session
    army = session.get(ArmyRow, army_id)
    if army is None:
        raise PreconditionError(f"unknown army {army_id!r}")
    if army.destination_id is not None:
        raise PreconditionError(f"army {army_id!r} is already marching")
    if army.location_id == destination_id:
        raise PreconditionError(f"army {army_id!r} is already at {destination_id!r}")
    if session.get(LocationRow, destination_id) is None:
        raise PreconditionError(f"unknown destination {destination_id!r}")

    active_siege = session.execute(
        select(SiegeRow).where(SiegeRow.army_id == army_id, SiegeRow.status == "active")
    ).scalars().first()
    if active_siege is not None:
        active_siege.status = "lifted"

    graph = _load_route_graph(session)
    plan = graph.shortest_path(
        army.location_id, destination_id, allowed_modes=ARMY_ALLOWED_MODES
    )
    if plan is None:
        raise PreconditionError(
            f"no marchable route from {army.location_id!r} to {destination_id!r}"
        )

    clock = SqlAlchemyWorldClock(session)
    start_date = clock.current_date
    duration_days = max(1, math.ceil(plan.total_days))
    arrival_date = start_date.add_days(duration_days)
    origin_id = army.location_id

    army.destination_id = destination_id

    schedule_event(
        session,
        id=f"sched_{uuid.uuid4().hex}",
        execute_at=arrival_date,
        type="army_arrival",
        payload={"army_id": army_id, "origin_id": origin_id, "duration_days": duration_days},
    )

    return Event(
        id=f"evt_{uuid.uuid4().hex}",
        type="army_departed",
        occurred_on=start_date,
        location_id=origin_id,
        payload={
            "army_id": army_id,
            "destination_id": destination_id,
            "expected_arrival": arrival_date.model_dump(),
        },
    )


def complete_army_arrival(
    tx: SqlAlchemyWorldTransaction, *, army_id: str, duration_days: int, arrival_date: GameDate
) -> Event:
    """Applies march wear (supply consumption, fatigue, starvation
    morale) for the trip's `duration_days`, then moves the army — the
    army equivalent of `application.services.movement`'s travel-arrival
    handling, called from `advance_time`'s `"army_arrival"` branch."""
    session = tx.session
    army = session.get(ArmyRow, army_id)
    if army is None or army.destination_id is None:  # pragma: no cover - defensive
        raise PreconditionError(f"army_arrival fired for unknown/idle army {army_id!r}")

    penalty = starvation_morale_penalty(army.supplies, duration_days)
    army.supplies = consume_supplies(army.supplies, duration_days)
    army.fatigue = gain_fatigue(army.fatigue, duration_days)
    army.morale = _clamp01(army.morale - penalty)

    destination_id = army.destination_id
    army.location_id = destination_id
    army.destination_id = None

    return Event(
        id=f"evt_{uuid.uuid4().hex}",
        type="army_arrived",
        occurred_on=arrival_date,
        location_id=destination_id,
        payload={"army_id": army_id, "destination_id": destination_id},
    )


def resolve_battle_between_armies(
    tx: SqlAlchemyWorldTransaction,
    *,
    attacker_army_id: str,
    defender_army_id: str,
    attacker_dragon_id: str | None,
    defender_dragon_id: str | None,
    battle_random_roll: float,
    dragon_wound_rolls: Mapping[str, float],
    commander_capture_roll: float,
) -> tuple[BattleResult, tuple[Event, ...]]:
    """A dragon only fights for a side if it's ridden by that army's
    `commander_character_id`, alive, and at the same location as the
    armies — no inferring which dragon "should" join a fight.

    Returns every event created: always `battle_resolved` first, plus a
    trailing `commander_captured` if the losing side's `loser_routed`
    commander was captured (Implementation Spec 023) — an orderly
    retreat never risks it, only a broken rout does, and even then it's
    a chance (`commander_capture_roll`), not a certainty."""
    session = tx.session
    attacker = session.get(ArmyRow, attacker_army_id)
    defender = session.get(ArmyRow, defender_army_id)
    if attacker is None:
        raise PreconditionError(f"unknown army {attacker_army_id!r}")
    if defender is None:
        raise PreconditionError(f"unknown army {defender_army_id!r}")
    if attacker.location_id != defender.location_id:
        raise PreconditionError("armies must be at the same location to engage")
    if attacker.owner_house_id == defender.owner_house_id:
        raise PreconditionError("an army cannot attack another army of the same house")

    attacker_composition = ArmyComposition(**_composition_kwargs(attacker))
    defender_composition = ArmyComposition(**_composition_kwargs(defender))
    if attacker_composition.total_manpower() <= 0:
        raise PreconditionError(f"army {attacker_army_id!r} has no soldiers left to fight")
    if defender_composition.total_manpower() <= 0:
        raise PreconditionError(f"army {defender_army_id!r} has no soldiers left to fight")

    attacker_dragon = _load_participating_dragon(tx, dragon_id=attacker_dragon_id, army=attacker)
    defender_dragon = _load_participating_dragon(tx, dragon_id=defender_dragon_id, army=defender)

    attacker_power = effective_power(
        attacker_composition,
        morale=attacker.morale,
        fatigue=attacker.fatigue,
        supplies=attacker.supplies,
        cohesion=attacker.cohesion,
        dragon_power_bonus=combat_power_bonus(attacker_dragon) if attacker_dragon else 0.0,
    )
    defender_power = effective_power(
        defender_composition,
        morale=defender.morale,
        fatigue=defender.fatigue,
        supplies=defender.supplies,
        cohesion=defender.cohesion,
        dragon_power_bonus=combat_power_bonus(defender_dragon) if defender_dragon else 0.0,
    )

    result = resolve_battle(
        attacker_power=attacker_power,
        defender_power=defender_power,
        random_roll=battle_random_roll,
    )

    _apply_casualties(attacker, result.attacker_casualty_fraction)
    _apply_casualties(defender, result.defender_casualty_fraction)
    attacker.morale = _clamp01(attacker.morale + result.attacker_morale_change)
    defender.morale = _clamp01(defender.morale + result.defender_morale_change)

    if attacker_dragon is not None:
        _apply_dragon_wound(
            tx,
            attacker_dragon,
            side_lost=result.winner != "attacker",
            random_roll=dragon_wound_rolls.get(attacker_dragon.id, 1.0),
        )
    if defender_dragon is not None:
        _apply_dragon_wound(
            tx,
            defender_dragon,
            side_lost=result.winner != "defender",
            random_roll=dragon_wound_rolls.get(defender_dragon.id, 1.0),
        )

    clock = SqlAlchemyWorldClock(session)
    battle_event = Event(
        id=f"evt_{uuid.uuid4().hex}",
        type="battle_resolved",
        occurred_on=clock.current_date,
        location_id=attacker.location_id,
        payload={
            "attacker_army_id": attacker_army_id,
            "defender_army_id": defender_army_id,
            "winner": result.winner,
            "attacker_casualty_fraction": result.attacker_casualty_fraction,
            "defender_casualty_fraction": result.defender_casualty_fraction,
            "loser_routed": result.loser_routed,
        },
    )
    events: list[Event] = [battle_event]

    loser_army = defender if result.winner == "attacker" else attacker
    winner_army = attacker if result.winner == "attacker" else defender
    capture_event = _maybe_capture_commander(
        tx,
        loser_army=loser_army,
        winner_house_id=winner_army.owner_house_id,
        loser_routed=result.loser_routed,
        margin=result.margin,
        random_roll=commander_capture_roll,
        occurred_on=battle_event.occurred_on,
    )
    if capture_event is not None:
        events.append(capture_event)

    return result, tuple(events)


def _maybe_capture_commander(
    tx: SqlAlchemyWorldTransaction,
    *,
    loser_army: ArmyRow,
    winner_house_id: str,
    loser_routed: bool,
    margin: float,
    random_roll: float,
    occurred_on: GameDate,
) -> Event | None:
    commander_id = loser_army.commander_character_id
    if commander_id is None:
        return None
    state = tx.session.get(CharacterStateRow, commander_id)
    if state is None or not state.alive or state.held_by_house_id is not None:
        return None
    if not resolve_commander_capture(
        loser_routed=loser_routed, margin=margin, random_roll=random_roll
    ):
        return None

    state.held_by_house_id = winner_house_id
    return Event(
        id=f"evt_{uuid.uuid4().hex}",
        type="commander_captured",
        occurred_on=occurred_on,
        actor_ids=(commander_id,),
        location_id=loser_army.location_id,
        payload={
            "army_id": loser_army.id,
            "commander_id": commander_id,
            "held_by_house_id": winner_house_id,
        },
    )


def _load_route_graph(session: Session) -> RouteGraph:
    rows = session.execute(select(RouteRow)).scalars().all()
    return RouteGraph(
        RouteEdge(
            row.id, row.from_location_id, row.to_location_id, tuple(row.modes), row.travel_days
        )
        for row in rows
    )


def _composition_kwargs(army: ArmyRow) -> dict[str, int]:
    return {troop_type: getattr(army, troop_type) for troop_type in TROOP_TYPES}


def _apply_casualties(army: ArmyRow, casualty_fraction: float) -> None:
    for troop_type in TROOP_TYPES:
        count = getattr(army, troop_type)
        setattr(army, troop_type, max(0, round(count * (1.0 - casualty_fraction))))


def _load_participating_dragon(
    tx: SqlAlchemyWorldTransaction, *, dragon_id: str | None, army: ArmyRow
) -> Dragon | None:
    if dragon_id is None:
        return None
    dragon = load_dragon(tx, dragon_id)
    if dragon is None:
        raise PreconditionError(f"unknown dragon {dragon_id!r}")
    if dragon.rider_character_id != army.commander_character_id:
        raise PreconditionError(
            f"dragon {dragon_id!r} is not ridden by army {army.id!r}'s commander"
        )
    state = tx.session.get(DragonStateRow, dragon_id)
    if state is None or not state.alive:
        raise PreconditionError(f"dragon {dragon_id!r} cannot fight: not alive")
    if state.location_id != army.location_id:
        raise PreconditionError(f"dragon {dragon_id!r} is not at the army's location")
    return dragon


def _apply_dragon_wound(
    tx: SqlAlchemyWorldTransaction, dragon: Dragon, *, side_lost: bool, random_roll: float
) -> None:
    wounded = apply_battle_wound(dragon, side_lost=side_lost, random_roll=random_roll)
    if wounded.health != dragon.health:
        state = tx.session.get(DragonStateRow, dragon.id)
        state.health = wounded.health


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))
