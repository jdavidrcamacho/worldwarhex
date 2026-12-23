"""Reusable tile indices and neighbor lookups for one map."""

from collections import defaultdict
from collections.abc import Set
from functools import cached_property
from math import atan2, floor, pi
from typing import Optional

from .hexes import Tile, are_adjacent


class TileGraph:
    """Keep immutable map geometry separate from changing units and ownership."""

    def __init__(self, tiles: list[Tile]) -> None:
        """Precompute tile neighbors using spatial buckets."""
        self.tiles = tiles
        buckets = defaultdict(list)
        neighbors = [[] for _ in tiles]
        # A shared edge puts centers sqrt(3) apart, within one 2-unit bucket.
        # Compare only with earlier tiles and record both directions at once.
        for index, tile in enumerate(tiles):
            x, y = floor(tile.x / 2), floor(tile.y / 2)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for other in buckets.get((x + dx, y + dy), ()):
                        if are_adjacent(tile, tiles[other]):
                            neighbors[index].append(other)
                            neighbors[other].append(index)
            buckets[x, y].append(index)
        self.neighbors = tuple(tuple(sorted(row)) for row in neighbors)

    @cached_property
    def coasts(self):
        """Both sides of every land-water boundary."""
        return frozenset(
            i
            for i, neighbors in enumerate(self.neighbors)
            if any(self.tiles[n].terrain != self.tiles[i].terrain for n in neighbors)
        )

    @cached_property
    def terrain_neighbors(self) -> tuple[tuple[int, ...], ...]:
        """Cache traversable edges for repeated land and sea route searches."""
        return tuple(
            tuple(i for i in adjacent if self.tiles[i].terrain == tile.terrain)
            for tile, adjacent in zip(self.tiles, self.neighbors)
        )

    @cached_property
    def edge_neighbors(self) -> tuple[dict[int, int], ...]:
        """Map hex edges to neighboring tiles once for repeated map redraws."""
        edges = []
        for tile, adjacent in zip(self.tiles, self.neighbors):
            by_edge = {}
            for index in adjacent:
                other = self.tiles[index]
                angle = atan2(other.y - tile.y, other.x - tile.x)
                by_edge[round(angle / (pi / 3) - 0.5) % 6] = index
            edges.append(by_edge)
        return tuple(edges)

    @cached_property
    def indices(self) -> dict[Tile, int]:
        """Index the final tiles after generation has placed capitals and terrain."""
        indices = {}
        for index, tile in enumerate(self.tiles):
            indices.setdefault(tile, index)
        return indices

    def index(self, tile: Tile) -> int:
        """Find the tile index, preserving the lookup error for unknown tiles."""
        index = self.indices.get(tile)
        return self.tiles.index(tile) if index is None else index

    def reachable(
        self,
        start: int,
        distance: int,
        terrain: Optional[str] = None,
        occupied: Set[int] = frozenset(),
        *,
        stop_at_rough: bool = False,
    ) -> set[int]:
        """Walk at most distance edges, optionally filtering terrain and occupancy."""
        frontier = {start}
        seen = {start}
        for _ in range(distance):
            frontier = {
                neighbor
                for index in frontier
                if not stop_at_rough or index == start or not self.tiles[index].feature
                for neighbor in self.neighbors[index]
                if neighbor not in seen
                and neighbor not in occupied
                and (terrain is None or self.tiles[neighbor].terrain == terrain)
            }
            if not frontier:
                break
            seen.update(frontier)
        return seen - {start}
