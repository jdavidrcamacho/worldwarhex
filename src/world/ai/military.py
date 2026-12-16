"""Local expansion, recovery and combat decisions for computer units."""

from typing import TYPE_CHECKING, Callable, Optional

from ..maps.combat import CombatExchange, CombatObserver, attacker_win_chance
from .territory import approach, targets

if TYPE_CHECKING:
    from ..maps.model import WorldState

ActionObserver = Callable[
    ["WorldState", str, Optional[int], Optional[int], Optional[CombatExchange]], None
]

MIN_ATTACK_CHANCE = 0.60


def manage_military(
    world: "WorldState",
    player_key: str,
    roll: Callable[[], float],
    on_combat: Optional[CombatObserver] = None,
    on_action: Optional[ActionObserver] = None,
) -> "WorldState":
    """Queue recovery and choose tactical orders for the player's units this turn."""
    if on_action:
        # The opening view includes newly deployed units, even on quiet turns.
        on_action(world, player_key, None, None, None)
    positions = [
        unit.tile_index for unit in world.units if unit.controller == player_key
    ]
    waiting = []
    for position in positions:
        tile = world.tiles[position]
        unit = world.unit_at(tile)
        if unit is None or unit.controller != player_key:
            continue
        if world.can_conquer(tile):
            world = world.conquer(tile)
            if on_action:
                on_action(world, player_key, position, position, None)
            continue

        attacks = []
        for target in world.attack_tiles(tile):
            defender = world.unit_at(world.tiles[target])
            if defender is not None:
                chance = attacker_win_chance(unit, defender, world.tiles[target])
                indirect = (
                    unit.spec.fire_range
                    and target not in world.graph.neighbors[position]
                )
                if indirect or (chance >= MIN_ATTACK_CHANCE and unit.health > 10):
                    attacks.append((bool(indirect), chance, -defender.health, -target))
        if attacks:
            _, _, _, target = max(attacks)
            world, exchange = world.attack(tile, -target, roll())
            if on_action:
                on_action(world, player_key, position, -target, exchange)
            if on_combat is not None and exchange is not None:
                on_combat(tile, world.tiles[-target], exchange)
            continue

        objectives = targets(world, player_key)
        landings = world.landing_tiles(tile) & objectives.keys()
        if landings:
            target = max(landings, key=lambda index: (objectives[index], -index))
            world = world.land_fleet(tile, target)
            if on_action:
                on_action(world, player_key, position, target, None)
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
                if on_action:
                    on_action(world, player_key, position, destination, None)
        if len(blocked) == len(waiting):
            break
        waiting = blocked

    # Only units that stayed idle can spend their order on recovery.
    for position in blocked:
        unit = world.unit_at(world.tiles[position])
        for stat in ("health", "attack", "defence"):
            if world.can_recover(unit, stat):
                world = world.update_unit(unit.queue_recovery(stat, world.round_number))
                break
    return world
