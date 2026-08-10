"""Persistence layer: SQLAlchemy models, repositories, and the concrete
`WorldTransaction` adapter backing `campaign.sqlite`.

Implements the ports declared in `domain` (`WorldTransaction`) against
SQLite (Implementation Spec 002). `WorldClock` as a first-class adapter
(with scheduler-aware `advance`) lands in Spec 006 — for now the clock
columns on `campaign` are read/written directly by callers that need them.
"""

from westeros_sim.persistence.engine import bootstrap_campaign, create_campaign_engine
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction

__all__ = [
    "SqlAlchemyWorldTransaction",
    "bootstrap_campaign",
    "create_campaign_engine",
]
