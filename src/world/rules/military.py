"""World-level military rules."""

from dataclasses import replace
from typing import TYPE_CHECKING, Optional

from ..maps.combat import CombatExchange, resolve_exchange
from ..maps.hexes import Tile
from ..maps.statistics import record_statistics
from ..maps.unit_types import UNIT_TYPES
from ..maps.units import STAT_ACTIONS, MapUnit
from .territory import surviving_claims

if TYPE_CHECKING:
    from ..maps.model import WorldState


def delete_unit(world: "WorldState", tile: Tile) -> "WorldState":
    """Remove a unit and cancel its claim regardless of its round orders."""
    unit = world.unit_at(tile)
    if (
        not world.can_issue_orders
        or unit is None
        or unit.controller != world.active_player.player_id
    ):
        return world
    return remove_unit(world, unit)


def remove_unit(world: "WorldState", unit: "MapUnit") -> "WorldState":
    """Apply removal and loss accounting after the caller checks eligibility."""
    world = replace(
        world, units=tuple(other for other in world.units if other is not unit)
    )
    world = replace(world, pending_conquests=surviving_claims(world))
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
        stop_at_rough=True,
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


def attack_range(world: "WorldState", tile: Tile) -> set[int]:
    """Return threatened hexes for the selected unit.

    Artillery and destroyers can fire across the coast. Ship-to-ship attacks
    still require an open sea approach.
    """
    attacker = world.unit_at(tile)
    if (
        world.result
        or attacker is None
        or not attacker.can_use_action("attack", world.round_number)
    ):
        return set()
    spec = attacker.spec
    if spec.terrain == "Land":
        targets = {
            index
            for index in world.graph.neighbors[attacker.tile_index]
            if world.tiles[index].terrain == "Land"
        }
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
            if origin == attacker.tile_index or not world.tiles[origin].feature
            for neighbor in world.graph.neighbors[origin]
            if world.tiles[neighbor].terrain == "Sea"
        }
    if spec.fire_range:
        targets.update(
            index
            for index in world.graph.reachable(attacker.tile_index, spec.fire_range)
            if spec.fire_range_against(world.tiles[index].terrain)
        )
    return targets


def attack_tiles(world: "WorldState", tile: Tile) -> set[int]:
    """Restrict the attack footprint to occupied enemy tiles."""
    targets = attack_range(world, tile)
    attacker = world.unit_at(tile)
    if not targets or attacker is None:
        return set()
    return {
        unit.tile_index
        for unit in world.units
        if unit.controller != attacker.controller and unit.tile_index in targets
    }


def attack(
    world: "WorldState", tile: Tile, destination: int, roll: float
) -> tuple["WorldState", Optional[CombatExchange]]:
    """Resolve a legal attack and return the updated world and combat exchange.

    Attacks leave surviving units in place. Indirect fire deals reduced
    damage without retaliation. Remove interrupted claims.
    """
    if destination not in world.attack_tiles(tile):
        return world, None
    attacker = world.unit_at(tile)
    defender = world.unit_at(world.tiles[destination])
    exchange = resolve_exchange(
        attacker, defender, roll, world.tiles[destination], world=world
    )
    attacker_health = attacker.health - exchange.attacker_damage
    defender_health = defender.health - exchange.defender_damage
    updated_attacker = replace(
        attacker.use_action("attack", world.round_number),
        health=attacker_health,
        experience=min(10, attacker.experience + 1),
        attack=max(0, attacker.attack - (20 if exchange.indirect else 10)),
    )
    updated_defender = replace(
        defender, health=defender_health, experience=min(10, defender.experience + 1)
    )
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
    opponent = next(
        player.name
        for player in world.players
        if player.player_id == defender.controller
    )
    detail = (
        f"attacked {opponent} at hex {destination + 1} · "
        f"{attacker.spec.name} −{exchange.attacker_damage} HP / "
        f"{defender.spec.name} −{exchange.defender_damage} HP"
    )
    if not attacker_health:
        detail += " · Attacker lost"
    if not defender_health:
        detail += " · Defender lost"
    world = world.record_event(attacker.controller, defender.controller, detail)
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
    origin = world.graph.index(tile)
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
            if unit.tile_index == origin
            else unit
            for unit in world.units
        ),
    )


def move(world: "WorldState", tile: Tile, destination: int) -> "WorldState":
    """Move to a legal destination, spend the tactical action, and deduct half maximum defence."""
    if destination not in world.movement_tiles(tile):
        return world
    origin = world.graph.index(tile)
    return replace(
        world,
        units=tuple(
            replace(
                unit,
                tile_index=destination,
                last_moved_round=world.round_number,
                defence=max(0, unit.defence - unit.spec.max_defence // 2),
                entrenched=False,
            )
            if unit.tile_index == origin
            else unit
            for unit in world.units
        ),
    )


def idle_units(world: "WorldState") -> tuple["MapUnit", ...]:
    """List active units with a legal tactical or recovery choice."""
    if not world.can_issue_orders:
        return ()
    return actionable_units(world, world.active_player.player_id)


def actionable_units(world: "WorldState", player_id: str) -> tuple["MapUnit", ...]:
    """Find units with a remaining legal decision for any human or computer seat."""
    if world.result:
        return ()
    idle = []
    for unit in world.units:
        if unit.controller != player_id or not unit.can_move(world.round_number):
            continue
        tile = world.tiles[unit.tile_index]
        if (
            world.movement_tiles(tile)
            or world.attack_tiles(tile)
            or world.can_conquer(tile)
            or world.landing_tiles(tile)
            or any(world.can_recover(unit, stat) for stat in STAT_ACTIONS)
        ):
            idle.append(unit)
    return tuple(idle)


def cancel_order(world: "WorldState", tile: Tile) -> "WorldState":
    """Withdraw an unresolved conquest or recovery without undoing completed actions."""
    unit = world.unit_at(tile)
    if (
        not world.can_issue_orders
        or unit is None
        or unit.controller != world.active_player.player_id
        or not (unit.recovery or "conquer" in unit.used_actions)
    ):
        return world
    updated = replace(
        unit,
        recovery=(),
        used_actions=tuple(
            action for action in unit.used_actions if action != "conquer"
        ),
    )
    world = world.update_unit(updated)
    return replace(world, pending_conquests=surviving_claims(world))
