"""Rank conquest objectives and route units through connected terrain."""

from collections import deque
from typing import TYPE_CHECKING, Optional

from ..maps.units import MapUnit, Supply
from ..rules.game_mode import GameMode
from .tactics import cover

if TYPE_CHECKING:
    from ..maps.model import WorldState


def targets(world: "WorldState", player_key: str) -> dict[int, int]:
    """Score unreserved land objectives by ownership, capital status, and factories."""
    capital, enemy, neutral = {
        GameMode.CAPITAL_CONQUEST: (12, 6, 0),
        GameMode.TOTAL_CONQUEST: (8, 6, 2),
        GameMode.TERRITORIAL_DOMINATION: (6, 6, 5),
    }[world.victory_settings.mode]
    reserved = {index for index, _ in world.pending_conquests}
    player = next(p for p in world.players if p.player_id == player_key)
    factory_weight = 2 if player.personality == "industrial" else 4
    return {
        index: (
            (
                capital
                if province.capital_of and province.owner_id
                else enemy
                if province.owner_id
                else neutral
            )
            + province.resources.factories // factory_weight
        )
        for index, province in enumerate(world.provinces)
        if province and province.owner_id != player_key and index not in reserved
    }


def _firing_positions(
    world: "WorldState", unit: MapUnit, objectives: dict[int, int]
) -> dict[int, int]:
    """Score positions against enemies, who stay fixed during friendly movement."""
    terrain = unit.spec.terrain
    adjacent = world.graph.neighbors
    scores = {}
    for enemy in world.units:
        radius = unit.spec.fire_range_against(enemy.spec.terrain)
        if enemy.controller == unit.controller or (
            enemy.spec.terrain != terrain and not radius
        ):
            continue
        neighbors = adjacent[enemy.tile_index]
        positions = (
            world.graph.reachable(enemy.tile_index, radius) if radius else neighbors
        )
        if unit.kind == "artillery":
            positions = positions.difference(neighbors)
        score = 8 + objectives.get(enemy.tile_index, 0)
        for index in positions:
            if world.tiles[index].terrain == terrain:
                scores[index] = max(score, scores.get(index, 0))
    return scores


def _objectives(
    world: "WorldState", unit: MapUnit, objectives: dict[int, int], cache: dict
) -> dict[int, int]:
    """Reuse enemy scores for one movement phase, accounting for moving allies."""
    adjacent = world.graph.neighbors
    blocked = {other.tile_index for other in world.units}
    if unit.spec.can_deploy:
        shores = {}
        for index, score in objectives.items():
            if index in blocked:
                continue
            for sea in adjacent[index]:
                if world.tiles[sea].terrain == "Sea":
                    shores[sea] = max(score, shores.get(sea, score))
        return shores

    # Tanks and infantry have the same attack reach and claim objectives.
    role = "front" if unit.spec.can_conquer else unit.kind
    if role not in cache:
        scores = objectives.copy() if unit.spec.can_conquer else {}
        for index, score in _firing_positions(world, unit, objectives).items():
            scores[index] = max(scores.get(index, 0), score)
        cache[role] = scores
    scores = cache[role].copy()
    if unit.kind == "artillery":
        for ally in world.units:
            if ally.controller == unit.controller and ally.spec.can_conquer:
                for index in adjacent[ally.tile_index]:
                    if world.tiles[index].terrain == "Land":
                        scores.setdefault(index, 1)
    for index in blocked:
        scores.pop(index, None)
    return scores


def approach(
    world: "WorldState",
    unit: "MapUnit",
    destinations: set[int],
    objectives: dict[int, int],
    *,
    position_cache: Optional[dict] = None,
) -> int:
    """Return a legal move toward the best reachable objective, or the current tile.

    Search connected terrain. Allied units can be crossed in the planned route
    after this turn's move. Transports route to sea tiles beside land objectives.
    """
    if not destinations:
        return unit.tile_index
    objective_tiles = _objectives(
        world, unit, objectives, {} if position_cache is None else position_cache
    )
    if not objective_tiles:
        return unit.tile_index
    terrain = unit.spec.terrain
    adjacent = world.graph.terrain_neighbors
    seen = {
        other.tile_index for other in world.units if other.controller != unit.controller
    }
    if unit.kind == "artillery":
        destinations = {
            step for step in destinations if seen.isdisjoint(adjacent[step])
        }
        if not destinations:
            return unit.tile_index
    # Rate the actual first move, even when the objective is several turns away.
    # Ships must be free to cross open water between islands.
    adjustment = {}
    for step in destinations:
        score = 0
        if terrain == "Land":
            if world.supply_at(step, unit.controller) is Supply.ISOLATED:
                score -= 5
            if unit.kind == "infantry":
                score += cover(world, step, unit.kind) // 10
        adjustment[step] = score

    frontier = deque([(unit.tile_index, 0, unit.tile_index)])
    seen.add(unit.tile_index)
    best = None
    ceiling = max(objective_tiles.values()) + max(adjustment.values())
    while frontier:
        index, distance, step = frontier.popleft()
        # Breadth-first distances never decrease. Even the best remaining
        # objective and first step cannot beat a strictly higher score.
        if best is not None and ceiling - distance < best[0]:
            break
        if index in objective_tiles and step in destinations:
            choice = (
                objective_tiles[index] - distance + adjustment[step],
                -distance,
                -step,
            )
            if best is None or choice > best:
                best = choice
        for neighbor in adjacent[index]:
            if neighbor in seen or (
                step == unit.tile_index and neighbor not in destinations
            ):
                continue
            seen.add(neighbor)
            frontier.append(
                (
                    neighbor,
                    distance + 1,
                    neighbor
                    if step == index
                    and distance < unit.spec.move_range
                    and neighbor in destinations
                    else step,
                )
            )
    return -best[2] if best is not None else unit.tile_index
