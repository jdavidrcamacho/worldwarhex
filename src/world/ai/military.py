"""Local expansion, recovery and combat decisions for computer units."""

from typing import TYPE_CHECKING, Callable

from ..maps.combat import attacker_win_chance
from ..maps.hexes import has_sea_neighbor

if TYPE_CHECKING:
    from ..maps.hexes import Tile
    from ..maps.model import WorldState

MIN_ATTACK_CHANCE = 0.60


def neutral_targets(world: "WorldState") -> list[int]:
    reserved = {index for index, _ in world.pending_conquests}
    return [
        index
        for index, tile in enumerate(world.tiles)
        if tile.terrain == "Land"
        and index not in reserved
        and world.owner(tile) is None
    ]


def resource_score(tile: "Tile") -> int:
    stats = tile.resources
    return (
        stats.manpower + stats.food + stats.energy + 200 * stats.factories
        if stats
        else 0
    )


def manage_military(
    world: "WorldState", player_key: str, roll: Callable[[], float]
) -> "WorldState":
    positions = [
        unit.tile_index for unit in world.units if unit.controller == player_key
    ]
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

        neutral = set(neutral_targets(world))
        landings = world.landing_tiles(tile) & neutral
        if landings:
            target = max(
                landings, key=lambda index: (resource_score(world.tiles[index]), -index)
            )
            world = world.land_fleet(tile, target)
            continue
        destinations = world.movement_tiles(tile)
        if not destinations:
            continue
        reachable_neutral = destinations & neutral
        if reachable_neutral:
            target = max(
                reachable_neutral,
                key=lambda index: (resource_score(world.tiles[index]), -index),
            )
            world = world.move(tile, target)
        elif unit.spec.can_deploy:
            shores = [
                world.tiles[index]
                for index in neutral
                if has_sea_neighbor(world.tiles[index], world.tiles)
            ]
            if shores:

                def distance(position: "Tile") -> float:
                    return min(
                        (position.x - shore.x) ** 2 + (position.y - shore.y) ** 2
                        for shore in shores
                    )

                target = min(
                    destinations,
                    key=lambda index: (distance(world.tiles[index]), index),
                )
                if distance(world.tiles[target]) < distance(tile):
                    world = world.move(tile, target)
    return world
