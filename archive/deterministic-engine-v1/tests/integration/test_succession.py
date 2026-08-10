"""Implementation Spec 024: automatic title succession when a
title-holder dies — the application-layer orchestration around
`domain.family.succession.resolve_heir`."""

from __future__ import annotations

from sqlalchemy.orm import Session

from westeros_sim.application.services.intrigue import start_assassination_plot
from westeros_sim.application.services.succession import resolve_succession_on_death
from westeros_sim.domain.time import GameDate
from westeros_sim.persistence.models.characters import CharacterRow, CharacterStateRow
from westeros_sim.persistence.models.intrigue import PlotRow
from westeros_sim.persistence.models.titles import TitleHolderRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction
from westeros_sim.simulation.intrigue import run_plot_tick

LAW = "male-preference_cognatic_primogeniture"


def _add_character(
    engine, *, character_id: str, sex: str, birth_year: int | None = None,
    father_id: str | None = None, mother_id: str | None = None, alive: bool = True,
) -> None:
    with Session(engine) as session:
        session.add(
            CharacterRow(
                id=character_id, name=character_id, sex=sex, birth_year=birth_year,
                birth_moon=1 if birth_year else None, birth_day=1 if birth_year else None,
                father_id=father_id, mother_id=mother_id,
            )
        )
        session.flush()
        session.add(
            CharacterStateRow(
                character_id=character_id, alive=alive,
                location_id="dragonstone" if alive else None,
            )
        )
        session.commit()


def _add_title(engine, *, title_id: str, holder_id: str, succession_law: str | None) -> None:
    with Session(engine) as session:
        session.add(
            TitleHolderRow(
                title_id=title_id, holder_character_id=holder_id, succession_law=succession_law
            )
        )
        session.commit()


def test_no_titles_held_produces_no_events(seeded_engine) -> None:
    _add_character(seeded_engine, character_id="nobody_important", sex="male")

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        events = resolve_succession_on_death(
            tx, deceased_id="nobody_important", occurred_on=GameDate(year=130, moon=1, day=1)
        )
        assert events == []


def test_a_living_son_inherits_a_primogeniture_title(seeded_engine) -> None:
    _add_character(seeded_engine, character_id="lord", sex="male")
    _add_character(seeded_engine, character_id="son", sex="male", birth_year=100, father_id="lord")
    _add_title(seeded_engine, title_id="lord_of_the_tides", holder_id="lord", succession_law=LAW)

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        events = resolve_succession_on_death(
            tx, deceased_id="lord", occurred_on=GameDate(year=130, moon=1, day=1)
        )
        assert len(events) == 1
        assert events[0].type == "title_inherited"
        assert events[0].payload["to_character_id"] == "son"
        tx.commit()

    with Session(seeded_engine) as session:
        holder = session.get(TitleHolderRow, "lord_of_the_tides")
        assert holder.holder_character_id == "son"


def test_conquest_and_designated_heir_leave_the_title_vacant(seeded_engine) -> None:
    _add_character(seeded_engine, character_id="king", sex="male")
    _add_character(
        seeded_engine, character_id="prince", sex="male", birth_year=100, father_id="king"
    )
    _add_title(seeded_engine, title_id="iron_throne", holder_id="king", succession_law="conquest")

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        events = resolve_succession_on_death(
            tx, deceased_id="king", occurred_on=GameDate(year=130, moon=1, day=1)
        )
        assert events == []

    with Session(seeded_engine) as session:
        holder = session.get(TitleHolderRow, "iron_throne")
        assert holder.holder_character_id == "king"  # unchanged, still vacant of a real heir


def test_a_dead_child_is_not_a_candidate(seeded_engine) -> None:
    _add_character(seeded_engine, character_id="lord", sex="male")
    _add_character(
        seeded_engine, character_id="dead_son", sex="male", birth_year=100,
        father_id="lord", alive=False,
    )
    _add_character(
        seeded_engine, character_id="living_daughter", sex="female", birth_year=105,
        father_id="lord",
    )
    _add_title(seeded_engine, title_id="lord_of_the_tides", holder_id="lord", succession_law=LAW)

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        events = resolve_succession_on_death(
            tx, deceased_id="lord", occurred_on=GameDate(year=130, moon=1, day=1)
        )
        assert len(events) == 1
        assert events[0].payload["to_character_id"] == "living_daughter"


def test_no_living_children_leaves_the_title_untransferred(seeded_engine) -> None:
    _add_character(seeded_engine, character_id="lord", sex="male")
    _add_title(seeded_engine, title_id="lord_of_the_tides", holder_id="lord", succession_law=LAW)

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        events = resolve_succession_on_death(
            tx, deceased_id="lord", occurred_on=GameDate(year=130, moon=1, day=1)
        )
        assert events == []


def test_a_successful_assassination_automatically_inherits_the_title(seeded_engine) -> None:
    # end-to-end through the real plot machinery, not just the
    # succession service in isolation — start_assassination_plot,
    # forced to full progress, then a plot tick whose roll guarantees
    # the attempt succeeds
    _add_character(seeded_engine, character_id="lord", sex="male")
    _add_character(seeded_engine, character_id="heir", sex="male", birth_year=100, father_id="lord")
    _add_title(seeded_engine, title_id="lord_of_the_tides", holder_id="lord", succession_law=LAW)

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        event = start_assassination_plot(
            tx, plot_id="plot_1", sponsor_id="jacaerys", target_id="lord",
            participant_ids=(), resources=0.0,
        )
        tx.append_event(event)
        tx.commit()

    with Session(seeded_engine) as session:
        session.get(PlotRow, "plot_1").progress = 0.9
        session.commit()

    with Session(seeded_engine) as session:
        tx = SqlAlchemyWorldTransaction(session)
        events = run_plot_tick(
            tx, "plot_1", exposure_roll=1.0, assassination_roll=0.0,
            occurred_on=GameDate(year=130, moon=1, day=11),
        )
        tx.commit()
        assert [e.type for e in events] == ["death", "title_inherited"]
        assert events[1].payload["to_character_id"] == "heir"

    with Session(seeded_engine) as session:
        holder = session.get(TitleHolderRow, "lord_of_the_tides")
        assert holder.holder_character_id == "heir"
