"""Simulation services: deterministic RNG, scheduler, NPC goal evaluation,
strategic ticks.

`rng.py` (Implementation Spec 003) is implemented; `scheduler.py` (Spec
006), `npc_ai.py` (Spec 010), and `ticks.py` (Spec 014) are added by their
respective specs — see docs/architecture.md §95.
"""

from westeros_sim.simulation.rng import RNGStream, Roll, SimulationRNG

__all__ = ["Roll", "RNGStream", "SimulationRNG"]
