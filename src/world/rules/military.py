"""World-level military rules."""

from dataclasses import replace
from typing import TYPE_CHECKING, Optional

from ..maps.combat import CombatExchange, resolve_exchange
from ..maps.hexes import Tile
from ..maps.statistics import record_statistics
from ..maps.unit_types import UNIT_TYPES
from .territory import surviving_claims

if TYPE_CHECKING:
    from ..maps.model import WorldState


def delete_unit(world: "WorldState", tile: Tile) -> "WorldState":
    """Remove a unit that has not spent its tactical action this round."""
    unit = world.unit_at(tile)
    if world.result or unit is None or not unit.can_move(world.round_number):
        return world
    world = replace(
        world, units=tuple(other for other in world.units if other is not unit)
    )
    return record_statistics(world, unit.controller, units_lost=1)


def movement_tiles(world: "WorldState", tile: Tile) -> set[int]:
    """Return unoccupied tile indices reachable by the unit's terrain and move range."""
    unit = world.unit_at(tile)
    if world.result or unit is None or not unit.can_move(world.round_number):
        return set()
    return world.graph.reachable(
        unit.tile_index,
        unit.spec.move_range,
        unit.spec.terrain,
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
    return world.graph.reachable(
        unit.tile_index, 1, "Land", {other.tile_index for other in world.units}
    )


def attack_tiles(world: "WorldState", tile: Tile) -> set[int]:
    """Return legal enemy targets for the selected unit.

    Direct attacks need an unobstructed approach. Artillery can target land
    units within its firing range, including across occupied hexes.
    """
    attacker = world.unit_at(tile)
    if (
        world.result
        or attacker is None
        or not attacker.can_use_action("attack", world.round_number)
    ):
        return set()
    spec = attacker.spec
    if spec.fire_range:
        targets = world.graph.reachable(attacker.tile_index, spec.fire_range)
    else:
        approaches = world.graph.reachable(
            attacker.tile_index,
            spec.move_range - 1,
            spec.terrain,
            {unit.tile_index for unit in world.units},
        )
        targets = {
            neighbor
            for origin in approaches | {attacker.tile_index}
            for neighbor in world.graph.neighbors[origin]
        }
    return {
        unit.tile_index
        for unit in world.units
        if unit.controller != attacker.controller
        and world.tiles[unit.tile_index].terrain == spec.terrain
        and unit.tile_index in targets
    }


def attack(
    world: "WorldState", tile: Tile, destination: int, roll: float
) -> tuple["WorldState", Optional[CombatExchange]]:
    """Resolve a legal attack and return the updated world and combat exchange.

    A surviving attacker advances after a close-range kill. Indirect fire
    deals reduced damage without retaliation or movement. Remove interrupted claims.
    """
    if destination not in world.attack_tiles(tile):
        return world, None
    attacker = world.unit_at(tile)
    defender = world.unit_at(world.tiles[destination])
    exchange = resolve_exchange(attacker, defender, roll)
    indirect = (
        attacker.spec.fire_range
        and destination not in world.graph.neighbors[attacker.tile_index]
    )
    if indirect:
        exchange = CombatExchange(
            exchange.attacker_won,
            0,
            min(defender.health, 20 if exchange.attacker_won else 5),
        )
    attacker_health = attacker.health - exchange.attacker_damage
    defender_health = defender.health - exchange.defender_damage
    advances = not defender_health and not indirect
    updated_attacker = replace(
        attacker.use_action("attack", world.round_number),
        health=attacker_health,
        tile_index=destination if advances else attacker.tile_index,
        last_moved_round=world.round_number if advances else attacker.last_moved_round,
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
    if not attacker_health:
        world = record_statistics(world, defender.controller, units_destroyed=1)
        world = record_statistics(world, attacker.controller, units_lost=1)
    if not defender_health:
        world = record_statistics(world, attacker.controller, units_destroyed=1)
        world = record_statistics(world, defender.controller, units_lost=1)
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
