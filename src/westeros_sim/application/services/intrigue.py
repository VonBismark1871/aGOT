"""Starting a plot (docs/architecture.md §37, Implementation Spec 018).
`start_assassination_plot` is the only way a `PlotRow` is created — the
player calls this, never `kill_character` directly (§37's whole point).
Advancing an existing plot tick by tick is `simulation.intrigue`'s job
(mirroring `simulation.ticks`/`simulation.upkeep`'s split from this
module), since it self-reschedules the same way strategic ticks and
monthly upkeep do.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy import select

from westeros_sim.application.services.economy import check_solvency, spend
from westeros_sim.domain.errors import PreconditionError
from westeros_sim.domain.events import Event
from westeros_sim.domain.intrigue.model import initial_secrecy
from westeros_sim.persistence.clock import SqlAlchemyWorldClock
from westeros_sim.persistence.models.characters import CharacterRow, CharacterStateRow
from westeros_sim.persistence.models.intrigue import PlotParticipantRow, PlotRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction


def get_plot(tx: SqlAlchemyWorldTransaction, plot_id: str) -> PlotRow | None:
    return tx.session.get(PlotRow, plot_id)


def list_participants(tx: SqlAlchemyWorldTransaction, plot_id: str) -> list[str]:
    stmt = select(PlotParticipantRow.character_id).where(PlotParticipantRow.plot_id == plot_id)
    return list(tx.session.execute(stmt).scalars().all())


def start_assassination_plot(
    tx: SqlAlchemyWorldTransaction,
    *,
    plot_id: str,
    sponsor_id: str,
    target_id: str,
    participant_ids: Sequence[str],
    resources: float,
) -> Event:
    session = tx.session
    if sponsor_id == target_id:
        raise PreconditionError("a character cannot plot against themselves")

    sponsor = session.get(CharacterRow, sponsor_id)
    sponsor_state = session.get(CharacterStateRow, sponsor_id)
    if sponsor is None or sponsor_state is None or not sponsor_state.alive:
        raise PreconditionError(f"{sponsor_id!r} cannot sponsor a plot: not alive or unknown")
    target_state = session.get(CharacterStateRow, target_id)
    if target_state is None or not target_state.alive:
        raise PreconditionError(f"{target_id!r} cannot be plotted against: not alive or unknown")
    if session.get(PlotRow, plot_id) is not None:
        raise PreconditionError(f"plot {plot_id!r} already exists")

    for participant_id in participant_ids:
        participant_state = session.get(CharacterStateRow, participant_id)
        if participant_state is None or not participant_state.alive:
            raise PreconditionError(
                f"plot participant {participant_id!r} is not alive or unknown"
            )

    if resources > 0:
        if sponsor.house_id is None or not check_solvency(tx, sponsor.house_id, resources):
            raise PreconditionError(f"{sponsor_id!r} cannot afford to commit {resources:g} gold")

    clock = SqlAlchemyWorldClock(session)
    occurred_on = clock.current_date

    plot_event = Event(
        id=f"evt_{uuid.uuid4().hex}",
        type="plot_started",
        occurred_on=occurred_on,
        actor_ids=(sponsor_id, *participant_ids),
        payload={"plot_id": plot_id, "type": "assassination", "target_id": target_id},
    )

    if resources > 0:
        spend(
            tx,
            house_id=sponsor.house_id,  # type: ignore[arg-type]
            amount=resources,
            reason=f"Funding a plot against {target_id}.",
            source_event=plot_event,
        )

    session.add(
        PlotRow(
            id=plot_id,
            type="assassination",
            sponsor_id=sponsor_id,
            target_id=target_id,
            secrecy=initial_secrecy(len(participant_ids)),
            progress=0.0,
            resources=resources,
            status="active",
        )
    )
    session.flush()  # plot must exist before plot_participants' FK on plot_id
    for participant_id in participant_ids:
        session.add(PlotParticipantRow(plot_id=plot_id, character_id=participant_id))

    return plot_event
