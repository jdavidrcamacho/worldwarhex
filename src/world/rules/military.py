"""World-level military rules."""

from dataclasses import replace
from typing import TYPE_CHECKING, Optional

from ..maps.combat import CombatExchange, resolve_exchange
from ..maps.hexes import Tile, are_adjacent
from ..maps.unit_types import UNIT_TYPES
from ..maps.units import MOVE_RANGE, UNIT_TERRAIN, reachable_tiles
from .territory import surviving_claims

if TYPE_CHECKING:
    from ..maps.model import WorldState


def delete_unit(world: "WorldState", tile: Tile) -> "WorldState":
    """Remove a unit that has not spent its tactical action this round."""
    unit = world.unit_at(tile)
    if world.result or unit is None or not unit.can_move(world.round_number):
        return world
    return replace(
        world, units=tuple(other for other in world.units if other is not unit)
    )


def movement_tiles(world: "WorldState", tile: Tile) -> set[int]:
    """Return unoccupied tile indices reachable by the unit's terrain and move range."""
    unit = world.unit_at(tile)
    if world.result or unit is None or not unit.can_move(world.round_number):
        return set()
    return reachable_tiles(
        world.tiles,
        tile,
        UNIT_TERRAIN[unit.kind],
        MOVE_RANGE[unit.kind],
        {other.tile_index for other in world.units},
    )


def landing_tiles(world: "WorldState", tile: Tile) -> set[int]:
    """Return empty land hexes a fleet may deploy onto this round."""
    unit = world.unit_at(tile)
    if (
        world.result
        or unit is None
        or not unit.spec.can_deploy
        or tile.terrain != "Sea"
        or not unit.can_use_action("deploy", world.round_number)
    ):
        return set()
    return reachable_tiles(
        world.tiles, tile, "Land", 1, {other.tile_index for other in world.units}
    )


def attack_tiles(world: "WorldState", tile: Tile) -> set[int]:
    """Find reachable enemies without allowing travel through occupied hexes."""
    attacker = world.unit_at(tile)
    if (
        world.result
        or attacker is None
        or not attacker.can_use_action("attack", world.round_number)
    ):
        return set()
    terrain = UNIT_TERRAIN[attacker.kind]
    approaches = reachable_tiles(
        world.tiles,
        tile,
        terrain,
        MOVE_RANGE[attacker.kind] - 1,
        {unit.tile_index for unit in world.units},
    )
    origins = (tile, *(world.tiles[index] for index in approaches))
    return {
        unit.tile_index
        for unit in world.units
        if unit.controller != attacker.controller
        and world.tiles[unit.tile_index].terrain == terrain
        and any(
            are_adjacent(origin, world.tiles[unit.tile_index]) for origin in origins
        )
    }


def attack(
    world: "WorldState", tile: Tile, destination: int, roll: float
) -> tuple["WorldState", Optional[CombatExchange]]:
    """Resolve a legal attack and return the updated world and combat exchange.

    A surviving attacker advances if the defender is destroyed. Remove any
    conquest interrupted by the exchange. Invalid attacks return the original
    world and None.
    """
    if destination not in world.attack_tiles(tile):
        return world, None
    attacker = world.unit_at(tile)
    defender = world.unit_at(world.tiles[destination])
    exchange = resolve_exchange(attacker, defender, roll)
    attacker_health = attacker.health - exchange.attacker_damage
    defender_health = defender.health - exchange.defender_damage
    updated_attacker = replace(
        attacker.use_action("attack", world.round_number),
        health=attacker_health,
        tile_index=destination if not defender_health else attacker.tile_index,
        last_moved_round=world.round_number
        if not defender_health
        else attacker.last_moved_round,
    )
    updated_defender = replace(defender, health=defender_health)
    units = tuple(
        updated_attacker
        if unit is attacker
        else updated_defender
        if unit is defender
        else unit
        for unit in world.units
        if (unit is not attacker or attacker_health)
        and (unit is not defender or defender_health)
    )
    world = replace(world, units=units)
    return replace(world, pending_conquests=surviving_claims(world)), exchange


def land_fleet(world: "WorldState", tile: Tile, destination: int) -> "WorldState":
    """Convert a transport to infantry on a legal adjacent land tile.

    Carry over stat deficits subject to infantry limits and spend the unit's
    movement for the round.
    """
    if destination not in world.landing_tiles(tile):
        return world
    return replace(
        world,
        units=tuple(
            replace(
                unit,
                kind="infantry",
                health=max(
                    1,
                    UNIT_TYPES["infantry"].max_health
                    - (unit.spec.max_health - unit.health),
                ),
                attack=max(
                    0,
                    UNIT_TYPES["infantry"].max_attack
                    - (unit.spec.max_attack - unit.attack),
                ),
                defence=max(
                    0,
                    UNIT_TYPES["infantry"].max_defence
                    - (unit.spec.max_defence - unit.defence),
                ),
                tile_index=destination,
                last_moved_round=world.round_number,
            )
            if world.tiles[unit.tile_index] is tile
            else unit
            for unit in world.units
        ),
    )


def move(world: "WorldState", tile: Tile, destination: int) -> "WorldState":
    """Move to a legal destination, spend the tactical action, and deduct 50 defence."""
    if destination not in world.movement_tiles(tile):
        return world
    return replace(
        world,
        units=tuple(
            replace(
                unit,
                tile_index=destination,
                last_moved_round=world.round_number,
                defence=max(0, unit.defence - 50),
            )
            if world.tiles[unit.tile_index] is tile
            else unit
            for unit in world.units
        ),
    )
