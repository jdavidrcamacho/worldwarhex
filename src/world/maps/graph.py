"""Reusable tile indices and neighbor lookups for one map."""

from collections import defaultdict
from math import floor, sqrt
from typing import AbstractSet, Optional

from .hexes import Tile, are_adjacent


class TileGraph:
    """Keep immutable map geometry separate from changing units and ownership."""

    def __init__(self, tiles: list[Tile]) -> None:
        """Index the map tiles and precompute their neighbors using spatial buckets."""
        self.tiles = tiles
        self.indices = {}
        buckets = defaultdict(list)
        cell_width = 2 * sqrt(3)
        cells = [
            (floor(tile.x / cell_width), floor(tile.y / cell_width)) for tile in tiles
        ]
        for index, (tile, cell) in enumerate(zip(tiles, cells)):
            self.indices.setdefault(tile, index)
            buckets[cell].append(index)
        self.neighbors = tuple(
            tuple(
                sorted(
                    neighbor
                    for dx in (-1, 0, 1)
                    for dy in (-1, 0, 1)
                    for neighbor in buckets.get((x + dx, y + dy), ())
                    if are_adjacent(tiles[index], tiles[neighbor])
                )
            )
            for index, (x, y) in enumerate(cells)
        )

    def index(self, tile: Tile) -> int:
        """Find the tile index, preserving the lookup error for unknown tiles."""
        index = self.indices.get(tile)
        return self.tiles.index(tile) if index is None else index

    def reachable(
        self,
        start: int,
        distance: int,
        terrain: Optional[str] = None,
        occupied: AbstractSet[int] = frozenset(),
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
