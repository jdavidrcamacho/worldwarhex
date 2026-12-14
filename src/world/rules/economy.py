"""Province resource increases."""

from dataclasses import replace
from typing import TYPE_CHECKING, Optional

from ..maps.hexes import Tile

if TYPE_CHECKING:
    from ..maps.model import WorldState


def increase_resource(
    world: "WorldState", resource: str, tile: Optional[Tile] = None
) -> "WorldState":
    """Spend one province resource increase this round if capacity permits.

    Use the active player's capital when no tile is provided. Invalid orders
    return the original world.
    """
    tile = world.active_player.start if tile is None else tile
    if not world.can_manage(tile):
        return world
    province = world.province_at(tile)
    if resource in province.increases or not province.resources.can_increase(resource):
        return world
    return world.with_province(
        tile,
        replace(
            province,
            resources=province.resources.increase(resource),
            increases=province.increases | {resource},
        ),
    )
