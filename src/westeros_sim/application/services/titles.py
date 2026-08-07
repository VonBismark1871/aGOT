"""Title transfer (docs/architecture.md §28-§29, §41, Implementation Spec
017). `transfer_title` is CLAUDE.md rule 3's own worked example brought
to life: `transfer_title()` is explicitly listed among the domain
functions the game-master agent must never call directly — only a
`CommandHandler` (here, `make_diplomatic_offer` on a `title_offered`
acceptance) reaches it, always tied to the `Event` that justifies it.
"""

from __future__ import annotations

from westeros_sim.domain.errors import PreconditionError
from westeros_sim.domain.events import Event
from westeros_sim.persistence.models.titles import TitleHolderRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction


def get_title_holder(tx: SqlAlchemyWorldTransaction, title_id: str) -> TitleHolderRow | None:
    return tx.session.get(TitleHolderRow, title_id)


def transfer_title(
    tx: SqlAlchemyWorldTransaction,
    *,
    title_id: str,
    from_character_id: str,
    to_character_id: str,
    source_event: Event,
) -> TitleHolderRow:
    holder = get_title_holder(tx, title_id)
    if holder is None:
        raise PreconditionError(f"unknown title {title_id!r}")
    if holder.holder_character_id != from_character_id:
        raise PreconditionError(
            f"{from_character_id!r} does not hold title {title_id!r} and cannot offer it"
        )
    holder.holder_character_id = to_character_id
    return holder
