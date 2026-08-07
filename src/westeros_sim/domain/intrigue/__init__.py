"""Plots and the assassination chain (docs/architecture.md §37,
Implementation Spec 018). Sponsors call `start_assassination_plot`; the
engine, not the player, decides whether the target actually dies.
"""

from westeros_sim.domain.intrigue.advance import PlotAdvanceResult, advance_plot, exposure_chance
from westeros_sim.domain.intrigue.model import PLOT_TYPES, Plot, initial_secrecy
from westeros_sim.domain.intrigue.resolution import resolve_assassination_attempt

__all__ = [
    "PLOT_TYPES",
    "Plot",
    "PlotAdvanceResult",
    "advance_plot",
    "exposure_chance",
    "initial_secrecy",
    "resolve_assassination_attempt",
]
