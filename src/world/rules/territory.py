"""Issue and resolve territorial claims at round boundaries."""

from dataclasses import replace
from typing import TYPE_CHECKING

from ..maps.hexes import Tile
from ..maps.production import Production

if TYPE_CHECKING:
    from ..maps.model import WorldState


def can_conquer(world: "WorldState", tile: Tile) -> bool:
    """Check whether the occupying unit can claim neutral or enemy land this round."""
    unit = world.unit_at(tile)
    province = world.province_at(tile)
    return (
        world.result is None
        and unit is not None
        and province is not None
        and province.owner_id != unit.controller
        and unit.can_use_action("conquer", world.round_number)
        and all(index != unit.tile_index for index, _ in world.pending_conquests)
    )


def conquer(world: "WorldState", tile: Tile) -> "WorldState":
    """Spend the occupying unit's action and queue the claim for round resolution."""
    if not can_conquer(world, tile):
        return world
    unit = world.unit_at(tile)
    return replace(
        world.update_unit(unit.use_action("conquer", world.round_number)),
        pending_conquests=(
            *world.pending_conquests,
            (unit.tile_index, unit.controller),
        ),
    )


def surviving_claims(world: "WorldState") -> tuple[tuple[int, str], ...]:
    """Only the occupying unit that spent a conquest action can finish it."""
    return tuple(
        (index, controller)
        for index, controller in world.pending_conquests
        if (unit := world.unit_at(world.tiles[index])) is not None
        and unit.controller == controller
        and (unit.spec.can_conquer or (unit.kind == "artillery" and unit.legacy_claim))
        and "conquer" in unit.used_actions
    )


def resolve_conquests(world: "WorldState") -> tuple["WorldState", set[str]]:
    """Transfer surviving claims and return the IDs of players whose capitals fell.

    Clear production at captured provinces and finish all transfers before the
    caller eliminates any players.
    """
    provinces = list(world.provinces)
    lost_capitals = set()
    for index, owner_id in surviving_claims(world):
        province = provinces[index]
        if province.capital_of == province.owner_id and province.capital_of is not None:
            lost_capitals.add(province.capital_of)
        world = world.record_event(
            owner_id,
            province.owner_id or "",
            f"captured hex {index + 1}" + (" (capital)" if province.capital_of else ""),
        )
        resources = province.resources
        if province.owner_id is not None and province.owner_id != owner_id:
            resources = replace(
                resources,
                manpower=resources.manpower * 9 // 10,
                energy=resources.energy * 9 // 10,
                factories=resources.factories * 4 // 5,
            )
        provinces[index] = replace(
            province,
            owner_id=owner_id,
            capital_of=None,
            former_city_name=world.city_name(world.tiles[index]),
            production=Production(),
            resources=resources,
            construction_manpower=0,
            increases=frozenset(),
        )
    return replace(
        world, provinces=tuple(provinces), pending_conquests=()
    ), lost_capitals
