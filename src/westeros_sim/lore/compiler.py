"""Validate `data/lore_src/**/*.yaml` and compile it into a fresh, read-only
`lore.sqlite` (docs/architecture.md §54-§57, Implementation Spec 004).

Two passes: (1) parse and validate every YAML file against its schema,
collecting *all* errors rather than stopping at the first one, so a lore
author sees everything wrong in one run; (2) check cross-references
(`house_id`, `seat_location_id`, `rider_character_id`, ...) once every
entity is known, since a location can reference a house that's defined in
a file compiled after it. Either pass failing aborts the compile — the
YAML is either wholly valid or nothing is written.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pydantic
import yaml
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from westeros_sim.lore.models import (
    LoreBase,
    LoreCharacterRow,
    LoreDragonRow,
    LoreHouseRow,
    LoreLocationRow,
    LoreRouteRow,
    LoreTitleRow,
)
from westeros_sim.lore.schemas import (
    CharacterLore,
    DragonLore,
    HouseLore,
    LocationLore,
    RouteLore,
    TitleLore,
)


class LoreValidationError(Exception):
    """Raised with every problem found across the whole source tree."""

    def __init__(self, errors: list[str]) -> None:
        self.errors = errors
        super().__init__("\n".join(errors))


@dataclass
class LoreBundle:
    characters: dict[str, CharacterLore]
    houses: dict[str, HouseLore]
    locations: dict[str, LocationLore]
    dragons: dict[str, DragonLore]
    titles: dict[str, TitleLore]
    routes: dict[str, RouteLore]

    def counts(self) -> dict[str, int]:
        return {
            "characters": len(self.characters),
            "houses": len(self.houses),
            "locations": len(self.locations),
            "dragons": len(self.dragons),
            "titles": len(self.titles),
            "routes": len(self.routes),
        }


def load_and_validate(source_dir: Path) -> LoreBundle:
    """Parse and validate every YAML file under `source_dir`'s category
    subdirectories. Raises `LoreValidationError` listing every problem
    found if any file is invalid or any id is duplicated."""
    errors: list[str] = []

    characters = _load_category(source_dir / "characters", CharacterLore, errors)
    houses = _load_category(source_dir / "houses", HouseLore, errors)
    locations = _load_category(source_dir / "locations", LocationLore, errors)
    dragons = _load_category(source_dir / "dragons", DragonLore, errors)
    titles = _load_category(source_dir / "titles", TitleLore, errors)
    routes = _load_category(source_dir / "routes", RouteLore, errors)

    if errors:
        raise LoreValidationError(errors)

    bundle = LoreBundle(characters, houses, locations, dragons, titles, routes)
    errors.extend(_check_cross_references(bundle))
    if errors:
        raise LoreValidationError(errors)

    return bundle


def compile_lore(source_dir: Path, output_path: Path) -> LoreBundle:
    """Validate `source_dir` and write it to `output_path` as a fresh
    `lore.sqlite`, replacing any file already there."""
    bundle = load_and_validate(source_dir)

    if output_path.exists():
        output_path.unlink()
    engine = create_engine(f"sqlite:///{output_path}")
    LoreBase.metadata.create_all(engine)

    with Session(engine) as session:
        session.add_all(_character_row(c) for c in bundle.characters.values())
        session.add_all(_house_row(h) for h in bundle.houses.values())
        session.add_all(_location_row(location) for location in bundle.locations.values())
        session.add_all(_dragon_row(d) for d in bundle.dragons.values())
        session.add_all(_title_row(t) for t in bundle.titles.values())
        session.add_all(_route_row(r) for r in bundle.routes.values())
        session.commit()

    engine.dispose()
    return bundle


def _load_category[T: pydantic.BaseModel](
    category_dir: Path, schema: type[T], errors: list[str]
) -> dict[str, T]:
    """Load every `*.yaml` file in `category_dir`.

    Each file holds either a single entity mapping, or a list of them —
    grouping related entities (e.g. one file per political faction) keeps
    the source tree from needing hundreds of one-line files while staying
    just as diff-friendly (§54).
    """
    entities: dict[str, T] = {}
    if not category_dir.is_dir():
        return entities

    for path in sorted(category_dir.glob("*.yaml")):
        try:
            raw = yaml.safe_load(path.read_text()) or []
        except yaml.YAMLError as exc:
            errors.append(f"{path}: {exc}")
            continue

        raw_entities = raw if isinstance(raw, list) else [raw]
        for position, item in enumerate(raw_entities):
            try:
                entity = schema.model_validate(item)
            except pydantic.ValidationError as exc:
                errors.append(f"{path} [{position}]: {exc}")
                continue

            entity_id = entity.id
            if entity_id in entities:
                errors.append(f"{path}: duplicate id {entity_id!r} in {category_dir.name}/")
                continue
            entities[entity_id] = entity

    return entities


def _check_cross_references(bundle: LoreBundle) -> list[str]:
    errors: list[str] = []

    def require(condition: bool, message: str) -> None:
        if not condition:
            errors.append(message)

    for char in bundle.characters.values():
        if char.house_id is not None:
            require(
                char.house_id in bundle.houses,
                f"character {char.id!r}: unknown house_id {char.house_id!r}",
            )
        if char.parentage is not None:
            for role, parent_id in (
                ("father_id", char.parentage.father_id),
                ("mother_id", char.parentage.mother_id),
            ):
                if parent_id is not None:
                    require(
                        parent_id in bundle.characters,
                        f"character {char.id!r}: unknown parentage.{role} {parent_id!r}",
                    )
            for candidate_id in char.parentage.disputed_candidates:
                require(
                    candidate_id in bundle.characters,
                    f"character {char.id!r}: unknown disputed_candidates entry {candidate_id!r}",
                )

    for house in bundle.houses.values():
        if house.seat_location_id is not None:
            require(
                house.seat_location_id in bundle.locations,
                f"house {house.id!r}: unknown seat_location_id {house.seat_location_id!r}",
            )
        if house.liege_house_id is not None:
            require(
                house.liege_house_id in bundle.houses,
                f"house {house.id!r}: unknown liege_house_id {house.liege_house_id!r}",
            )

    for dragon in bundle.dragons.values():
        if dragon.rider_character_id is not None:
            require(
                dragon.rider_character_id in bundle.characters,
                f"dragon {dragon.id!r}: unknown rider_character_id "
                f"{dragon.rider_character_id!r}",
            )

    for title in bundle.titles.values():
        if title.de_jure_liege_title_id is not None:
            require(
                title.de_jure_liege_title_id in bundle.titles,
                f"title {title.id!r}: unknown de_jure_liege_title_id "
                f"{title.de_jure_liege_title_id!r}",
            )
        if title.territory_location_id is not None:
            require(
                title.territory_location_id in bundle.locations,
                f"title {title.id!r}: unknown territory_location_id "
                f"{title.territory_location_id!r}",
            )
        if title.initial_holder_character_id is not None:
            require(
                title.initial_holder_character_id in bundle.characters,
                f"title {title.id!r}: unknown initial_holder_character_id "
                f"{title.initial_holder_character_id!r}",
            )

    for route in bundle.routes.values():
        require(
            route.from_location_id in bundle.locations,
            f"route {route.id!r}: unknown from_location_id {route.from_location_id!r}",
        )
        require(
            route.to_location_id in bundle.locations,
            f"route {route.id!r}: unknown to_location_id {route.to_location_id!r}",
        )
        require(
            route.from_location_id != route.to_location_id,
            f"route {route.id!r}: from_location_id and to_location_id are the same",
        )

    return errors


def _character_row(c: CharacterLore) -> LoreCharacterRow:
    parentage = c.parentage
    return LoreCharacterRow(
        id=c.id,
        name=c.name,
        sex=c.sex,
        house_id=c.house_id,
        birth_year=c.birth_year,
        birth_moon=c.birth_moon,
        birth_day=c.birth_day,
        father_id=parentage.father_id if parentage else None,
        mother_id=parentage.mother_id if parentage else None,
        parentage_status=parentage.status if parentage else None,
        parentage_disputed_candidates=list(parentage.disputed_candidates) if parentage else [],
        traits=dict(c.traits),
        tags=list(c.tags),
        source_refs=list(c.source_refs),
    )


def _house_row(h: HouseLore) -> LoreHouseRow:
    return LoreHouseRow(
        id=h.id,
        name=h.name,
        seat_location_id=h.seat_location_id,
        liege_house_id=h.liege_house_id,
        region=h.region,
        tags=list(h.tags),
        source_refs=list(h.source_refs),
    )


def _location_row(location: LocationLore) -> LoreLocationRow:
    return LoreLocationRow(
        id=location.id,
        name=location.name,
        type=location.type,
        region=location.region,
        pos_x=location.pos_x,
        pos_y=location.pos_y,
        source_refs=list(location.source_refs),
    )


def _dragon_row(d: DragonLore) -> LoreDragonRow:
    return LoreDragonRow(
        id=d.id,
        name=d.name,
        rider_character_id=d.rider_character_id,
        hatch_year=d.hatch_year,
        tags=list(d.tags),
        source_refs=list(d.source_refs),
    )


def _title_row(t: TitleLore) -> LoreTitleRow:
    return LoreTitleRow(
        id=t.id,
        name=t.name,
        de_jure_liege_title_id=t.de_jure_liege_title_id,
        territory_location_id=t.territory_location_id,
        initial_holder_character_id=t.initial_holder_character_id,
        succession_law=t.succession_law,
        source_refs=list(t.source_refs),
    )


def _route_row(r: RouteLore) -> LoreRouteRow:
    return LoreRouteRow(
        id=r.id,
        from_location_id=r.from_location_id,
        to_location_id=r.to_location_id,
        modes=list(r.modes),
        distance=r.distance,
        travel_days=dict(r.travel_days),
        source_refs=list(r.source_refs),
    )
