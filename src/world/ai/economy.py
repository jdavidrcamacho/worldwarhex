"""Resource development and production for computer-controlled provinces."""

from dataclasses import replace
from typing import TYPE_CHECKING

from ..maps.unit_types import UNIT_TYPES
from ..rules.military import remove_unit

if TYPE_CHECKING:
    from ..maps.model import WorldState


def free_transport_slot(
    world: "WorldState", player_key: str, indices: list[int]
) -> "WorldState":
    """Replace one stranded land reserve or idle garrison when a port can build now."""
    if any(u.controller == player_key and u.kind == "transport" for u in world.units):
        return world
    for i in indices:
        queue = world.production_at(world.tiles[i])
        if "transport" in queue.ready or "transport" in queue.pending:
            return world
    for i in indices:
        tile = world.tiles[i]
        queue = world.production_at(tile)
        for j, kind in enumerate(queue.ready):
            if UNIT_TYPES[kind].terrain == "Land":
                return world.with_production(
                    tile, replace(queue, ready=queue.ready[:j] + queue.ready[j + 1 :])
                )
    for i in indices:
        unit = world.unit_at(world.tiles[i])
        if (
            unit
            and unit.controller == player_key
            and unit.kind == "infantry"
            and unit.can_move(world.round_number)
            and not world.tiles[i].structure
        ):
            return remove_unit(world, unit)
    return world


def manage_economy(world: "WorldState", player_key: str) -> "WorldState":
    """Develop controlled provinces, deploy ready units, and queue affordable reinforcements."""
    player = next(player for player in world.players if player.player_id == player_key)
    indices = [world.graph.index(tile) for tile in world.controlled_tiles(player)]
    # Once the island is ours, develop the most promising port first.
    ports = [i for i in indices if world.supports_unit(world.tiles[i], "transport")]
    island = bool(ports) and not any(
        world.provinces[j] and world.provinces[j].owner_id != player_key
        for i in indices
        for j in world.graph.neighbors[i]
    )
    if island:
        port = max(
            ports,
            key=lambda i: (
                min(
                    world.provinces[i].resources.manpower,
                    UNIT_TYPES["transport"].manpower_cost,
                ),
                world.provinces[i].resources.energy,
            ),
        )
        indices.remove(port)
        indices.insert(0, port)
    slots = world.unit_limit(player) - world.unit_count(player)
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
        if slots == 0 and island and index in ports and player.controller == "computer":
            # Commit the replacement only when a transport can be queued immediately.
            candidate = free_transport_slot(world, player_key, indices)
            if candidate is not world and candidate.can_produce(site, "transport"):
                world = candidate.produce(site, "transport")
        if slots <= 0:
            continue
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
        # Keep the last coastal slot available for crossing water.
        if not enemies and (island or (ports and slots == 1)):
            choices = ("transport",)
        elif any(unit.spec.terrain == "Sea" for unit in enemies):
            choices = ("destroyer", "transport", "tank", "artillery", "infantry")
        elif any(unit.defence >= 60 for unit in enemies):
            choices = ("artillery", "tank", "infantry", "transport")
        elif enemies:
            choices = ("tank", "artillery", "infantry", "transport")
        elif nearby_land:
            choices = ("infantry", "tank", "artillery", "transport")
        else:
            choices = ("transport", "tank", "artillery", "infantry")
        # Do not pile up orders behind a blocked deployment of the same terrain.
        waiting = {UNIT_TYPES[k].terrain for k in world.production_at(site).ready}
        for kind in choices:
            if UNIT_TYPES[kind].terrain in waiting:
                continue
            if world.can_produce(site, kind):
                world = world.produce(site, kind)
                slots -= 1
                break
    return world
