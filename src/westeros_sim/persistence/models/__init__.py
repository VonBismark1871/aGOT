"""SQLAlchemy 2.0 ORM models backing `campaign.sqlite`
(docs/architecture.md §5, §9, §65).

One row in `campaign` per save file (§65); `characters`/`character_state`
follow the identity/mutable-state split from §9; `locations` and `routes`
are the travel graph (§25-§26); `activities` are long-running actions
(§24) and `scheduled_events` is the scheduler's queue (§23) — both land
with Spec 006; `title_holders` tracks current title ownership seeded by a
scenario (§28-29, Spec 005); `relationships`/`relationship_changes` are
directed, multidimensional, and explained (§11, Spec 009); `goals` is
NPC goal state (§12, Spec 010); `claims`/`character_beliefs` split world
truth from what a character thinks is true (§14-16, Spec 011);
`memories` are subjective, per-character interpretations of events
(§17-18, Spec 012); `house_treasuries` is gold/income/expenses per house
(§29, §33, Spec 015); `armies` is army composition/morale/supply/fatigue/
cohesion (§34, Spec 016); `dragons`/`dragon_state` are the same identity/
mutable-state split as `characters`/`character_state`, applied to dragons
(§36, Spec 016); `marriages` tracks married/betrothed unions (§31, Spec
017); `plots`/`plot_participants` track assassination plots (§37, Spec
018); `secrets`/`secret_knowledge` are `claims`/`character_beliefs`'
structurally-separate counterpart for hidden truths (§19, Spec 019);
`rumors` are claim-shaped propositions that spread with confidence/
distortion (§16, Spec 019); `spy_missions` tracks espionage (§38, Spec
019); `sieges` tracks a besieging army wearing down a hostile-held
location (§34-§36, Spec 022); `events` is the append-only ledger (§6,
§20); `command_log` is every committed command (§6, §42).
"""

from westeros_sim.persistence.models.activities import ActivityRow
from westeros_sim.persistence.models.base import Base
from westeros_sim.persistence.models.campaign import CampaignRow
from westeros_sim.persistence.models.characters import CharacterRow, CharacterStateRow
from westeros_sim.persistence.models.command_log import CommandLogRow
from westeros_sim.persistence.models.dragons import DragonRow, DragonStateRow
from westeros_sim.persistence.models.espionage import SpyMissionRow
from westeros_sim.persistence.models.events import EventRow
from westeros_sim.persistence.models.goals import GoalRow
from westeros_sim.persistence.models.houses import HouseTreasuryRow
from westeros_sim.persistence.models.intrigue import PlotParticipantRow, PlotRow
from westeros_sim.persistence.models.knowledge import BeliefRow, ClaimRow
from westeros_sim.persistence.models.locations import LocationRow
from westeros_sim.persistence.models.marriages import MarriageRow
from westeros_sim.persistence.models.memory import MemoryRow
from westeros_sim.persistence.models.military import ArmyRow
from westeros_sim.persistence.models.relationships import RelationshipChangeRow, RelationshipRow
from westeros_sim.persistence.models.routes import RouteRow
from westeros_sim.persistence.models.rumors import RumorRow
from westeros_sim.persistence.models.scheduled_events import ScheduledEventRow
from westeros_sim.persistence.models.secrets import SecretKnowledgeRow, SecretRow
from westeros_sim.persistence.models.siege import SiegeRow
from westeros_sim.persistence.models.titles import TitleHolderRow

__all__ = [
    "ActivityRow",
    "ArmyRow",
    "Base",
    "BeliefRow",
    "CampaignRow",
    "CharacterRow",
    "CharacterStateRow",
    "ClaimRow",
    "CommandLogRow",
    "DragonRow",
    "DragonStateRow",
    "EventRow",
    "GoalRow",
    "HouseTreasuryRow",
    "LocationRow",
    "MarriageRow",
    "MemoryRow",
    "PlotParticipantRow",
    "PlotRow",
    "RelationshipChangeRow",
    "RelationshipRow",
    "RouteRow",
    "RumorRow",
    "ScheduledEventRow",
    "SecretKnowledgeRow",
    "SecretRow",
    "SiegeRow",
    "SpyMissionRow",
    "TitleHolderRow",
]
