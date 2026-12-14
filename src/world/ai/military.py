"""Local expansion, recovery and combat decisions for computer units."""

from typing import TYPE_CHECKING, Callable

from ..maps.combat import attacker_win_chance
from .territory import approach, neighbors, targets

if TYPE_CHECKING:
    from ..maps.model import WorldState

MIN_ATTACK_CHANCE = 0.60


def manage_military(
    world: "WorldState", player_key: str, roll: Callable[[], float]
) -> "WorldState":
    """Queue recovery and choose tactical orders for the player's units this turn."""
    positions = [
        unit.tile_index for unit in world.units if unit.controller == player_key
    ]
    adjacent = neighbors(world) if positions else []
    for position in positions:
        tile = world.tiles[position]
        unit = world.unit_at(tile)
        if unit is None or unit.controller != player_key:
            continue
        for stat in ("health", "attack", "defence"):
            unit = unit.queue_recovery(stat)
        world = world.update_unit(unit)
        if world.can_conquer(tile):
            world = world.conquer(tile)
            continue

        attacks = []
        for target in world.attack_tiles(tile):
            defender = world.unit_at(world.tiles[target])
            if defender is not None:
                chance = attacker_win_chance(unit, defender)
                if chance >= MIN_ATTACK_CHANCE and unit.health > 10:
                    attacks.append((chance, -defender.health, -target))
        if attacks:
            _, _, target = max(attacks)
            world, _ = world.attack(tile, -target, roll())
            continue

        objectives = targets(world, player_key)
        landings = world.landing_tiles(tile) & objectives.keys()
        if landings:
            target = max(landings, key=lambda index: (objectives[index], -index))
            world = world.land_fleet(tile, target)
            continue
        destinations = world.movement_tiles(tile)
        if destinations and (unit.spec.can_conquer or unit.spec.can_deploy):
            world = world.move(
                tile, approach(world, unit, destinations, objectives, adjacent)
            )
    return world
