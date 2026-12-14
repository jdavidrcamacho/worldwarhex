"""Local expansion, recovery and combat decisions for computer units."""

from typing import TYPE_CHECKING, Callable, Optional

from ..maps.combat import CombatObserver, attacker_win_chance
from .territory import approach, targets

if TYPE_CHECKING:
    from ..maps.model import WorldState

MIN_ATTACK_CHANCE = 0.60


def manage_military(
    world: "WorldState",
    player_key: str,
    roll: Callable[[], float],
    on_combat: Optional[CombatObserver] = None,
) -> "WorldState":
    """Queue recovery and choose tactical orders for the player's units this turn."""
    positions = [
        unit.tile_index for unit in world.units if unit.controller == player_key
    ]
    waiting = []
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
                indirect = (
                    unit.spec.fire_range
                    and target not in world.graph.neighbors[position]
                )
                if indirect or (chance >= MIN_ATTACK_CHANCE and unit.health > 10):
                    attacks.append((bool(indirect), chance, -defender.health, -target))
        if attacks:
            _, _, _, target = max(attacks)
            world, exchange = world.attack(tile, -target, roll())
            if on_combat is not None and exchange is not None:
                on_combat(tile, world.tiles[-target], exchange)
            continue

        objectives = targets(world, player_key)
        landings = world.landing_tiles(tile) & objectives.keys()
        if landings:
            target = max(landings, key=lambda index: (objectives[index], -index))
            world = world.land_fleet(tile, target)
            continue
        waiting.append(position)

    # Give units whose routes were blocked one more chance after allies move.
    for _ in range(2):
        blocked = []
        for position in waiting:
            tile = world.tiles[position]
            unit = world.unit_at(tile)
            destinations = world.movement_tiles(tile)
            destination = (
                approach(world, unit, destinations, targets(world, player_key))
                if destinations
                else position
            )
            if destination == position:
                blocked.append(position)
            else:
                world = world.move(tile, destination)
        if len(blocked) == len(waiting):
            break
        waiting = blocked
    return world
