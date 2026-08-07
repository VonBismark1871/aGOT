"""The `claims` / `character_beliefs` tables (docs/architecture.md §14-§16).

`ClaimRow` is world truth — the same value regardless of who's asking.
`BeliefRow` is one character's (possibly wrong) opinion about a claim's
value; a character with no row here has no information about that claim
at all, which is a third state distinct from "believes true" and
"believes false" (§14's Larys: "unknown").
"""

from __future__ import annotations

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from westeros_sim.persistence.models.base import Base


class ClaimRow(Base):
    __tablename__ = "claims"

    id: Mapped[str] = mapped_column(primary_key=True)
    subject_id: Mapped[str] = mapped_column(ForeignKey("characters.id"))
    predicate: Mapped[str]
    value: Mapped[bool]
    description: Mapped[str]


class BeliefRow(Base):
    __tablename__ = "character_beliefs"

    character_id: Mapped[str] = mapped_column(ForeignKey("characters.id"), primary_key=True)
    claim_id: Mapped[str] = mapped_column(ForeignKey("claims.id"), primary_key=True)
    believed_value: Mapped[bool]
    confidence: Mapped[float]
    source: Mapped[str]
