"""Resource development and production for computer-controlled provinces."""

from typing import TYPE_CHECKING

from ..maps.hexes import are_adjacent

if TYPE_CHECKING:
    from ..maps.model import WorldState


def manage_economy(world: "WorldState", player_key: str) -> "WorldState":
    """Develop controlled provinces, deploy ready units, and queue affordable reinforcements."""
    player = next(player for player in world.players if player.player_id == player_key)
    indices = [world.tiles.index(tile) for tile in world.controlled_tiles(player)]
    for index in indices:
        for resource in ("food", "energy", "manpower", "factories"):
            world = world.increase_resource(resource, world.tiles[index])
        site = world.tiles[index]
        for kind in world.production_at(site).ready:
            destinations = world.deployment_tiles(site, kind)
            if destinations:
                destination = min(
                    destinations,
                    key=lambda target: (
                        world.owner(world.tiles[target]) is not None,
                        target,
                    ),
                )
                world = world.deploy(site, kind, destination)
        nearby_land = any(
            tile.terrain == "Land"
            and are_adjacent(site, tile)
            and world.owner(tile) is None
            for tile in world.tiles
        )
        choices = (
            ("infantry", "transport") if nearby_land else ("transport", "infantry")
        )
        for kind in choices:
            if world.can_produce(site, kind):
                world = world.produce(site, kind)
                break
    return world
