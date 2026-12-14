"""Resource development and production for computer-controlled provinces."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..maps.model import WorldState


def manage_economy(world: "WorldState", player_key: str) -> "WorldState":
    """Develop controlled provinces, deploy ready units, and queue affordable reinforcements."""
    player = next(player for player in world.players if player.player_id == player_key)
    indices = [world.graph.index(tile) for tile in world.controlled_tiles(player)]
    remaining = world.remaining_increases(player_key)
    for index in indices:
        for resource in ("food", "energy", "manpower", "factories"):
            if not remaining:
                break
            updated = world.increase_resource(resource, world.tiles[index])
            if updated is not world:
                world = updated
                remaining -= 1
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
            (province := world.provinces[neighbor]) is not None
            and province.owner_id is None
            for neighbor in world.graph.neighbors[index]
        )
        nearby = world.graph.reachable(index, 4)
        enemies = [
            unit
            for unit in world.units
            if unit.controller != player_key and unit.tile_index in nearby
        ]
        if any(unit.spec.terrain == "Sea" for unit in enemies):
            choices = ("destroyer", "transport", "tank", "artillery", "infantry")
        elif any(unit.defence >= 60 for unit in enemies):
            choices = ("artillery", "tank", "infantry", "transport")
        elif enemies:
            choices = ("tank", "artillery", "infantry", "transport")
        elif nearby_land:
            choices = ("infantry", "tank", "artillery", "transport")
        else:
            choices = ("transport", "tank", "artillery", "infantry")
        for kind in choices:
            if world.can_produce(site, kind):
                world = world.produce(site, kind)
                break
    return world
