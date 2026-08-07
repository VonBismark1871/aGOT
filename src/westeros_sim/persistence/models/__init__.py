"""SQLAlchemy 2.0 ORM models backing `campaign.sqlite`
(docs/architecture.md §5, §9, §65).

One row in `campaign` per save file (§65); `characters`/`character_state`
follow the identity/mutable-state split from §9; `locations` is the
travel-graph node set (§25-§26, filled in properly by Spec 006); `events`
is the append-only ledger (§6, §20); `command_log` is every committed
command (§6, §42).
"""

from westeros_sim.persistence.models.base import Base
from westeros_sim.persistence.models.campaign import CampaignRow
from westeros_sim.persistence.models.characters import CharacterRow, CharacterStateRow
from westeros_sim.persistence.models.command_log import CommandLogRow
from westeros_sim.persistence.models.events import EventRow
from westeros_sim.persistence.models.locations import LocationRow

__all__ = [
    "Base",
    "CampaignRow",
    "CharacterRow",
    "CharacterStateRow",
    "CommandLogRow",
    "EventRow",
    "LocationRow",
]
