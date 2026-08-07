"""Simulation services: deterministic RNG, scheduler, NPC goal evaluation,
strategic and economic ticks.

`rng.py` (Spec 003) and `scheduler.py` (Spec 006) are re-exported here.
`ticks.py` (Spec 014) and `upkeep.py` (Spec 015) are *not* — both depend
on `application.services` (for `start_travel`/treasury operations), and
`application.services.movement` depends back on `scheduler.schedule_event`;
re-exporting them here would make importing either package first a
circular import depending on ordering. Import them directly
(`from westeros_sim.simulation.ticks import ...`) where needed — that
stays acyclic since nothing in `application.services` imports `ticks` or
`upkeep`.
"""

from westeros_sim.simulation.rng import RNGStream, Roll, SimulationRNG
from westeros_sim.simulation.scheduler import pop_due_events, schedule_event

__all__ = [
    "RNGStream",
    "Roll",
    "SimulationRNG",
    "pop_due_events",
    "schedule_event",
]
