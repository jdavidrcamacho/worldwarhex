"""Local support, rotation and capital defence before general expansion."""

from collections import Counter
from dataclasses import replace
from typing import TYPE_CHECKING, Optional

from ..maps.combat import HEAVY_DAMAGE
from ..maps.hexes import DEFENCE_BONUS
from ..maps.units import Supply

if TYPE_CHECKING:
    from ..maps.model import Player, WorldState
    from ..maps.units import MapUnit
    from .military import ActionObserver


def cover(world: "WorldState", index: int, kind: str) -> int:
    """Use the same unit-specific cover as combat."""
    return DEFENCE_BONUS.get(world.tiles[index].feature, {}).get(kind, 0)


def retreat_destination(
    world: "WorldState", unit: "MapUnit", pressure: Counter
) -> Optional[int]:
    """Seek fewer adjacent enemies, then better access to repairs and cover."""
    pos = unit.tile_index
    safe = []
    for dest in world.movement_tiles(world.tiles[pos]):
        supply = world.supply_level(replace(unit, tile_index=dest))
        if supply is not Supply.ISOLATED and pressure[dest] < max(1, pressure[pos]):
            safe.append(
                (-pressure[dest], supply.repair, cover(world, dest, unit.kind), -dest)
            )
    return -max(safe)[-1] if safe else None


def prepare_front(
    world: "WorldState", player: "Player", on_action: Optional["ActionObserver"]
) -> tuple["WorldState", Optional[int]]:
    """Withdraw casualties, fill gaps and position support before rolling attacks.

    Return the guard position so a garrison may still fight or recover in place.
    """
    key = player.player_id
    home = world.graph.index(player.start)
    adjacent = world.graph.neighbors
    enemies = {u.tile_index: u for u in world.units if u.controller != key}
    pressure = Counter(
        i
        for pos, enemy in enemies.items()
        for i in adjacent[pos]
        if world.tiles[i].terrain == enemy.spec.terrain
    )
    army = [u for u in world.units if u.controller == key]
    front = [u for u in army if u.kind in ("tank", "infantry")]
    gaps = set()

    def move(source: int, destination: int) -> None:
        nonlocal world
        world = world.move(world.tiles[source], destination)
        if on_action:
            on_action(world, key, source, destination, None)

    for unit in army:
        pos = unit.tile_index
        tile = world.tiles[pos]
        if not unit.can_move(world.round_number):
            continue
        if home in enemies and home in world.attack_tiles(tile):
            continue
        if world.can_conquer(tile) and (
            world.provinces[pos].capital_of or not pressure[pos]
        ):
            continue
        wounded = unit.health <= HEAVY_DAMAGE[1]
        if not wounded and unit.attack:
            continue
        if pos != home and (pressure[pos] or not world.supplied(unit)):
            refuge = retreat_destination(world, unit, pressure)
            if refuge is not None:
                move(pos, refuge)
                if pressure[pos]:
                    gaps.add(pos)
                continue
        stat = "health" if wounded else "attack"
        if world.can_recover(unit, stat):
            world = world.update_unit(unit.queue_recovery(stat, world.round_number))

    # Only commit a permanent guard once the army has room to expand.
    danger = home in enemies or any(
        i in enemies and enemies[i].spec.terrain == "Land"
        for i in world.graph.reachable(home, 2)
    )
    guard = None
    minimum = {"defensive": 2, "aggressive": 6}.get(player.personality, 4)
    if danger or len(front) >= minimum:
        ring = {home, *adjacent[home]}
        defenders = [
            u
            for u in world.units
            if u.controller == key
            and u.tile_index in ring
            and u.kind in ("infantry", "tank")
        ]
        if defenders:
            guard = max(
                defenders,
                key=lambda u: (
                    u.tile_index == home,
                    u.kind == "infantry",
                    cover(world, u.tile_index, u.kind),
                    u.health,
                ),
            ).tile_index
        else:
            # Muster a nearby reserve even if the capital ring is empty.
            gaps.update(adjacent[home])
        if danger and not world.unit_at(player.start):
            gaps.add(home)

    # Move healthy reserves into vacated positions or onto a supplied flank.
    # A unit already in contact keeps its attack for the combat phase.
    allies = {
        u.tile_index
        for u in world.units
        if u.controller == key
        and u.spec.terrain == "Land"
        and u.attack
        and u.can_move(world.round_number)
    }
    engaged = {
        pos
        for pos, enemy in enemies.items()
        if enemy.spec.terrain == "Land" and allies.intersection(adjacent[pos])
    }
    if not gaps and not engaged:
        return world, guard
    for unit in sorted(front, key=lambda u: (u.kind != "infantry", -u.health)):
        pos = unit.tile_index
        if (
            unit.health <= HEAVY_DAMAGE[1]
            or not unit.attack
            or world.unit_at(world.tiles[pos]) is not unit
            or world.can_conquer(world.tiles[pos])
            or pressure[pos]
        ):
            continue
        candidates = []
        for dest in world.movement_tiles(world.tiles[pos]):
            if pos == guard and dest != home:
                continue
            flanks = engaged.intersection(adjacent[dest])
            if dest not in gaps and not flanks:
                continue
            if not world.supplied(replace(unit, tile_index=dest)):
                continue
            candidates.append(
                (
                    dest == home,
                    dest in gaps,
                    len(flanks),
                    cover(world, dest, unit.kind),
                    -pressure[dest],
                    -dest,
                )
            )
        if candidates:
            dest = -max(candidates)[-1]
            move(pos, dest)
            if dest == home or (guard is None and dest in adjacent[home]):
                guard = dest
                gaps.difference_update(adjacent[home])
    return world, guard
