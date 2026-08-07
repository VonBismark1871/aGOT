"""GoalRow round-trips through a real campaign.sqlite, and the invariant
checker catches an out-of-range value — mirrors the relationship tests'
coverage pattern for Spec 010's persistence side."""

from __future__ import annotations

import pytest
from sqlalchemy.orm import Session

from westeros_sim.domain.errors import InvariantViolationError
from westeros_sim.persistence.models.goals import GoalRow
from westeros_sim.persistence.repositories.goals import list_goals
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction


def test_goal_round_trips(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        session.add(
            GoalRow(
                id="goal_preserve_house",
                character_id="jacaerys",
                type="preserve_house",
                target_id="house_velaryon",
                priority=0.9,
                utility=0.8,
                progress=0.1,
                deadline_year=130,
                deadline_moon=6,
                deadline_day=1,
                visibility="public",
                status="active",
            )
        )
        session.commit()

    with Session(seeded_engine) as session:
        [goal] = list_goals(session, "jacaerys")
        assert goal.type == "preserve_house"
        assert goal.priority == 0.9
        assert goal.status == "active"


def test_goal_out_of_range_value_is_rejected_by_invariant_checker(seeded_engine) -> None:
    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        session.add(
            GoalRow(
                id="goal_bad",
                character_id="jacaerys",
                type="bad",
                priority=1.5,  # out of [0, 1]
                utility=0.5,
            )
        )
        with pytest.raises(InvariantViolationError, match="outside \\[0.0, 1.0\\]"):
            tx.commit()
