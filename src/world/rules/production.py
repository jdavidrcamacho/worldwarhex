"""World-level production rules."""

from dataclasses import replace
from typing import TYPE_CHECKING, Optional

from ..maps.hexes import Tile
from ..maps.statistics import record_statistics
from ..maps.unit_types import UNIT_TYPES
from ..maps.units import MapUnit

if TYPE_CHECKING:
    from ..maps.model import Player, WorldState


def available_production(
    world: "WorldState", tile: Optional[Tile] = None
) -> tuple[int, int]:
    """Return the selected province's unreserved manpower and factories."""
    tile = world.capital_tile(world.active_player) if tile is None else tile
    if tile is None:
        return 0, 0
    province = world.province_at(tile)
    if province is None:
        return 0, 0
    return province.production.available(
        province.resources.manpower - province.construction_manpower,
        province.resources.factories,
    )


def unit_count(world: "WorldState", player: "Player") -> int:
    """Count a player's deployed units and units pending or ready at owned provinces."""
    queues = (
        province.production
        for province in world.provinces
        if province is not None and province.owner_id == player.player_id
    )
    return sum(len(queue.pending) + len(queue.ready) for queue in queues) + sum(
        unit.controller == player.player_id for unit in world.units
    )


def supports_unit(world: "WorldState", tile: Tile, unit: str) -> bool:
    """Check the unit kind and require coastal land for ships."""
    spec = UNIT_TYPES.get(unit)
    return (
        spec is not None
        and tile.terrain == "Land"
        and (
            spec.terrain == "Land"
            or any(
                world.tiles[index].terrain == "Sea"
                for index in world.graph.neighbors[world.graph.index(tile)]
            )
        )
    )


def can_produce(world: "WorldState", tile: Tile, unit: str) -> bool:
    """Check province access, unit capacity, terrain, and unreserved resources."""
    if not world.supports_unit(tile, unit) or not world.can_manage(tile):
        return False
    manpower, factories = world.available_production(tile)
    spec = UNIT_TYPES[unit]
    # Check local resources before scanning the entire map for player capacity.
    if manpower < spec.manpower_cost or factories < spec.factory_cost:
        return False
    owner = world.owner(tile)
    return world.unit_count(owner) < world.unit_limit(owner)


def deployment_tiles(world: "WorldState", tile: Tile, kind: str) -> set[int]:
    """Return empty adjacent tiles where a ready unit of this kind can deploy."""
    if not world.can_manage(tile) or kind not in world.production_at(tile).ready:
        return set()
    return world.graph.reachable(
        world.graph.index(tile),
        1,
        UNIT_TYPES[kind].terrain,
        {unit.tile_index for unit in world.units},
    )


def produce(world: "WorldState", tile: Tile, unit: str) -> "WorldState":
    """Reserve province resources and queue a unit if production is permitted."""
    if not world.can_produce(tile, unit):
        return world
    owner = world.owner(tile)
    spec = UNIT_TYPES[unit]
    return record_statistics(
        world.with_production(tile, world.production_at(tile).queue(unit)),
        owner.player_id,
        manpower_used=spec.manpower_cost,
        factories_used=spec.factory_cost,
    )


def deploy(
    world: "WorldState", tile: Tile, unit: str, destination: int
) -> "WorldState":
    """Consume a ready order and place its unit under the province owner's control."""
    if destination not in world.deployment_tiles(tile, unit):
        return world
    spec = UNIT_TYPES[unit]
    return replace(
        world.with_production(tile, world.production_at(tile).deploy(unit)),
        units=(
            *world.units,
            MapUnit(
                unit,
                destination,
                defence=0 if spec.can_entrench else spec.max_defence,
                deployed_round=world.round_number,
                controller=world.owner(tile).player_id,
            ),
        ),
    )
