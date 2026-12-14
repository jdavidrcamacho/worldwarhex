"""Rank conquest objectives and route units through connected terrain."""

from collections import deque
from math import sqrt
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..maps.model import WorldState
    from ..maps.units import MapUnit


def targets(world: "WorldState", player_key: str) -> dict[int, int]:
    """Score unreserved land objectives by ownership, capital status, and factories."""
    reserved = {index for index, _ in world.pending_conquests}
    return {
        index: (
            (
                12
                if province.capital_of and province.owner_id
                else 6
                if province.owner_id
                else 0
            )
            + province.resources.factories // 4
        )
        for index, province in enumerate(world.provinces)
        if province and province.owner_id != player_key and index not in reserved
    }


def neighbors(world: "WorldState") -> list[tuple[int, ...]]:
    """Build an adjacency list indexed by tile from the staggered hex coordinates."""
    positions = [
        (round(tile.x / 1.5), round(tile.y * 2 / sqrt(3))) for tile in world.tiles
    ]
    indices = {position: index for index, position in enumerate(positions)}
    offsets = ((0, -2), (0, 2), (-1, -1), (-1, 1), (1, -1), (1, 1))
    return [
        tuple(
            indices[x + dx, y + dy] for dx, dy in offsets if (x + dx, y + dy) in indices
        )
        for x, y in positions
    ]


def approach(
    world: "WorldState",
    unit: "MapUnit",
    destinations: set[int],
    objectives: dict[int, int],
    adjacent: list[tuple[int, ...]],
) -> int:
    """Return a legal move toward the best reachable objective, or the current tile.

    Search connected, unoccupied terrain. Transports route to sea tiles beside
    land objectives. Rank goals by strategic score minus path length.
    """
    terrain = unit.spec.terrain
    blocked = {other.tile_index for other in world.units}
    objective_tiles = {
        index: score for index, score in objectives.items() if index not in blocked
    }
    if unit.spec.can_deploy:
        shores = {}
        for index, score in objective_tiles.items():
            for sea in adjacent[index]:
                if world.tiles[sea].terrain == "Sea":
                    shores[sea] = max(score, shores.get(sea, score))
        objective_tiles = shores

    frontier = deque([(unit.tile_index, 0, unit.tile_index)])
    seen = {unit.tile_index}
    choices = []
    while frontier:
        index, distance, step = frontier.popleft()
        if index in objective_tiles and step in destinations:
            choices.append((objective_tiles[index] - distance, -distance, -step))
        for neighbor in adjacent[index]:
            if (
                neighbor in seen
                or neighbor in blocked
                or world.tiles[neighbor].terrain != terrain
            ):
                continue
            seen.add(neighbor)
            frontier.append(
                (
                    neighbor,
                    distance + 1,
                    neighbor if distance < unit.spec.move_range else step,
                )
            )
    return -max(choices)[2] if choices else unit.tile_index
