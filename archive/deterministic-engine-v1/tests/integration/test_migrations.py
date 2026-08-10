"""Guards against schema drift between the Alembic migrations under
`migrations/` and the SQLAlchemy models under
`persistence/models/` — `alembic upgrade head` against an empty database
must produce exactly the tables `Base.metadata.create_all` would.
"""

from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

from westeros_sim.persistence.models import Base

REPO_ROOT = Path(__file__).resolve().parents[2]


def _alembic_config(db_url: str) -> Config:
    config = Config(str(REPO_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(REPO_ROOT / "migrations"))
    config.set_main_option("sqlalchemy.url", db_url)
    return config


def test_alembic_upgrade_head_matches_declarative_metadata(tmp_path) -> None:
    migrated_path = tmp_path / "migrated.sqlite"
    command.upgrade(_alembic_config(f"sqlite:///{migrated_path}"), "head")

    created_path = tmp_path / "created.sqlite"
    engine = create_engine(f"sqlite:///{created_path}")
    Base.metadata.create_all(engine)

    migrated_tables = set(inspect(create_engine(f"sqlite:///{migrated_path}")).get_table_names())
    created_tables = set(inspect(engine).get_table_names())

    # alembic_version is Alembic's own bookkeeping table, not part of our schema
    migrated_tables.discard("alembic_version")

    assert migrated_tables == created_tables
