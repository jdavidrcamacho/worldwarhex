"""Local expansion, recovery and combat decisions for computer units."""

from typing import TYPE_CHECKING, Callable, Optional

from ..maps.combat import (
    HEAVY_DAMAGE,
    LIGHT_DAMAGE,
    CombatExchange,
    CombatObserver,
    preview_exchange,
)
from .tactics import prepare_front
from .territory import approach, targets

if TYPE_CHECKING:
    from ..maps.model import WorldState
    from ..maps.units import MapUnit

ActionObserver = Callable[
    ["WorldState", str, Optional[int], Optional[int], Optional[CombatExchange]], None
]

MIN_ATTACK_CHANCE = {
    "aggressive": 0.48,
    "balanced": 0.60,
    "industrial": 0.60,
    "defensive": 0.70,
}
BLOCKED_ATTACK_CHANCE = 0.30


def _attack_target(
    world: "WorldState",
    unit: "MapUnit",
    targets_in_range: set[int],
    home: int,
    threshold: float,
) -> Optional[int]:
    """Rank legal shots, checking retreat options at most once per attacker."""
    attacks = []
    blocked = None
    for target in targets_in_range:
        defender = world.unit_at(world.tiles[target])
        preview = preview_exchange(unit, defender, world=world)
        finish = defender.health <= (
            preview.fire_damage[1] if preview.fire_damage else LIGHT_DAMAGE[0]
        )
        if target != home and preview.can_retaliate:
            if unit.health <= LIGHT_DAMAGE[1]:
                continue
            if preview.chance < threshold and not finish:
                # A blocked unit can risk a low-odds attack if it can survive a loss.
                if (
                    unit.health <= HEAVY_DAMAGE[1]
                    or preview.chance < BLOCKED_ATTACK_CHANCE
                ):
                    continue
                if blocked is None:
                    blocked = all(
                        world.provinces[i]
                        and world.provinces[i].owner_id == unit.controller
                        for i in world.movement_tiles(world.tiles[unit.tile_index])
                    )
                if not blocked:
                    continue
        attacks.append(
            (
                target == home,
                not preview.can_retaliate,
                finish,
                preview.fire_damage or (0, 0),
                preview.adjacent_enemies,
                preview.chance,
                -defender.health,
                -target,
            )
        )
    return -max(attacks)[-1] if attacks else None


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
    player = next(p for p in world.players if p.player_id == player_key)
    home = world.graph.index(world.capital_tile(player))
    threshold = MIN_ATTACK_CHANCE[player.personality]
    world, guard = prepare_front(world, player, on_action)
    # Fire batteries first. Later attacks see the actual damage and new odds.
    ready = sorted(
        (
            u
            for u in world.units
            if u.controller == player_key and u.can_move(world.round_number)
        ),
        key=lambda u: (not u.spec.fire_range, -u.attack),
    )
    waiting = []
    held = []
    for unit in ready:
        position = unit.tile_index
        tile = world.tiles[position]
        targets_in_range = world.attack_tiles(tile)
        if world.can_conquer(tile) and (
            home not in targets_in_range or world.provinces[position].capital_of
        ):
            world = world.conquer(tile)
            if on_action:
                on_action(world, player_key, position, position, None)
            continue

        target = _attack_target(world, unit, targets_in_range, home, threshold)
        if target is not None:
            world, exchange = world.attack(tile, target, roll())
            if on_action:
                on_action(world, player_key, position, target, exchange)
            if on_combat is not None and exchange is not None:
                on_combat(tile, world.tiles[target], exchange)
            continue

        if position == guard:
            held.append(position)
            continue
        if not unit.spec.can_deploy:
            waiting.append(position)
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
    objectives = targets(world, player_key) if waiting else {}
    position_cache = {}
    for _ in range(2):
        blocked = []
        for position in waiting:
            tile = world.tiles[position]
            unit = world.unit_at(tile)
            destinations = world.movement_tiles(tile)
            destination = approach(
                world, unit, destinations, objectives, position_cache=position_cache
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
    for position in held + blocked:
        unit = world.unit_at(world.tiles[position])
        for stat in ("health", "attack", "defence"):
            if world.can_recover(unit, stat):
                world = world.update_unit(unit.queue_recovery(stat, world.round_number))
                break
    return world
