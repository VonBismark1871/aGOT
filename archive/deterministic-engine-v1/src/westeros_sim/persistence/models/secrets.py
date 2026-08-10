"""The `secrets` / `secret_knowledge` tables (docs/architecture.md §19,
Implementation Spec 019).

Structurally the same shape as `claims`/`character_beliefs` — the split
that matters is behavioral, not schematic: no query tool ever selects
across all of `SecretRow`, only a specific `secret_id` a character
already has a `SecretKnowledgeRow` for (§19: "Claude не получает список
всех secrets. Engine получает.").
"""

from __future__ import annotations

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from westeros_sim.persistence.models.base import Base


class SecretRow(Base):
    __tablename__ = "secrets"

    id: Mapped[str] = mapped_column(primary_key=True)
    subject_id: Mapped[str] = mapped_column(ForeignKey("characters.id"))
    predicate: Mapped[str]
    value: Mapped[bool]
    description: Mapped[str]


class SecretKnowledgeRow(Base):
    __tablename__ = "secret_knowledge"

    secret_id: Mapped[str] = mapped_column(ForeignKey("secrets.id"), primary_key=True)
    character_id: Mapped[str] = mapped_column(ForeignKey("characters.id"), primary_key=True)
    confidence: Mapped[float]
    source: Mapped[str]
