"""The `armies` table (docs/architecture.md §34, Implementation Spec
016).

`owner_house_id` isn't a foreign key — houses live in `lore.sqlite`,
same relationship `house_treasuries`/`title_holders` already have to
their lore counterparts. `destination_id` is `None` while the army is
garrisoned and set for the duration of a `move_army` command, mirroring
`CharacterStateRow.current_activity`'s "is this actor busy" role but
without needing a separate `Activity` row — a scheduled `"army_arrival"`
event carries everything `advance_time` needs to complete the march
(Implementation Spec 016; see `application.services.military`).
"""

from __future__ import annotations

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from westeros_sim.persistence.models.base import Base


class ArmyRow(Base):
    __tablename__ = "armies"

    id: Mapped[str] = mapped_column(primary_key=True)
    owner_house_id: Mapped[str]
    commander_character_id: Mapped[str | None] = mapped_column(
        ForeignKey("characters.id"), default=None
    )
    location_id: Mapped[str] = mapped_column(ForeignKey("locations.id"))
    destination_id: Mapped[str | None] = mapped_column(ForeignKey("locations.id"), default=None)

    levies: Mapped[int] = mapped_column(default=0)
    men_at_arms: Mapped[int] = mapped_column(default=0)
    knights: Mapped[int] = mapped_column(default=0)
    archers: Mapped[int] = mapped_column(default=0)
    cavalry: Mapped[int] = mapped_column(default=0)
    mercenaries: Mapped[int] = mapped_column(default=0)

    morale: Mapped[float] = mapped_column(default=1.0)
    supplies: Mapped[float] = mapped_column(default=1.0)
    fatigue: Mapped[float] = mapped_column(default=0.0)
    cohesion: Mapped[float] = mapped_column(default=1.0)
