"""Scenario loader: applies a scenario's starting-state overrides on top of
compiled `lore.sqlite` to bootstrap a new `campaign.sqlite`
(docs/architecture.md §3, §81, Implementation Spec 005).
"""

from westeros_sim.scenarios.loader import (
    Scenario,
    ScenarioValidationError,
    bootstrap_campaign_from_scenario,
    load_scenario,
)

__all__ = [
    "Scenario",
    "ScenarioValidationError",
    "bootstrap_campaign_from_scenario",
    "load_scenario",
]
