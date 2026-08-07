"""Simulation services: deterministic RNG, scheduler, NPC goal evaluation,
strategic ticks.

`rng.py` (Spec 003) and `scheduler.py` (Spec 006) are implemented;
`npc_ai.py` (Spec 010) and `ticks.py` (Spec 014) are added by their
respective specs — see docs/architecture.md §95.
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
