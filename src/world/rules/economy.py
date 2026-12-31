"""Province resource increases."""

from dataclasses import replace
from typing import TYPE_CHECKING, Optional

from ..capitals.resources import CONSTRUCTION_MANPOWER
from ..maps.hexes import Tile

if TYPE_CHECKING:
    from ..maps.model import WorldState

ROUND_INCREASE_LIMIT = 10


def remaining_increases(world: "WorldState", player_id: str) -> int:
    """Count a player's unused increases using their provinces' saved round orders."""
    spent = sum(
        len(province.increases)
        for province in world.provinces
        if province is not None and province.owner_id == player_id
    )
    return max(0, ROUND_INCREASE_LIMIT - spent)


def increase_resource(
    world: "WorldState", resource: str, tile: Optional[Tile] = None
) -> "WorldState":
    """Raise one resource using the province owner's round budget.

    Each resource can increase once per province per round, subject to its
    cap and capacity. Use the active player's capital if no tile is given.
    Invalid orders return the original world.
    """
    tile = world.capital_tile(world.active_player) if tile is None else tile
    if tile is None:
        return world
    if not world.can_manage(tile):
        return world
    province = world.province_at(tile)
    if (
        resource in province.increases
        or not province.resources.can_increase(
            resource, world.available_production(tile)[0]
        )
        or not remaining_increases(world, province.owner_id)
    ):
        return world
    return world.with_province(
        tile,
        replace(
            province,
            resources=province.resources.increase(resource),
            increases=province.increases | {resource},
            construction_manpower=province.construction_manpower
            + CONSTRUCTION_MANPOWER.get(resource, 0),
        ),
    )
