"""Map data and procedural terrain generation."""

from dataclasses import dataclass, replace
from math import cos, exp, pi, sin, sqrt
from random import Random
from typing import Optional

COLUMNS, ROWS = 39, 25
CAPITAL_CITY = "Capital City"
CORNERS = tuple((cos(pi * i / 3), sin(pi * i / 3)) for i in range(6))


@dataclass(frozen=True)
class Tile:
    x: float
    y: float
    terrain: str
    structure: Optional[str] = None


@dataclass(frozen=True)
class Player:
    name: str
    controller: str
    color: str
    start: Tile


WorldState = tuple[list[Tile], tuple[Player, Player]]


def hex_centers(columns: int, rows: int) -> list[tuple[float, float]]:
    """Return the centers of the staggered hex grid in column order."""
    return [
        (1.5 * column, sqrt(3) * (row + 0.5 * (column % 2)))
        for column in range(columns)
        for row in range(rows)
    ]


def generate_world(rng: Random) -> WorldState:
    """Generate terrain and place two capitals on distinct land tiles."""
    # Overlapping hills give adjacent hexes related elevations.
    hills = [
        (rng.uniform(0, 33), rng.uniform(0, 25), rng.uniform(2, 5))
        for _ in range(9)
    ]

    def elevation(x: float, y: float) -> float:
        return sum(
            exp(-((x - hx) ** 2 + (y - hy) ** 2) / spread ** 2)
            for hx, hy, spread in hills
        )

    centers = hex_centers(COLUMNS, ROWS)
    # Sample the same elevation field more densely across the larger grid.
    scale_x = 33 / centers[-1][0]
    scale_y = 25 / max(y for _, y in centers)
    heights = [elevation(x * scale_x, y * scale_y) for x, y in centers]
    ranked = sorted(heights)
    sea_level = ranked[len(ranked) * 55 // 100]
    tiles = [
        Tile(x, y, "Sea" if height < sea_level else "Land")
        for (x, y), height in zip(centers, heights)
    ]

    land = [index for index, tile in enumerate(tiles) if tile.terrain == "Land"]
    human_index = rng.choice(land)
    home = tiles[human_index]
    computer_index = max(
        land, key=lambda index: (tiles[index].x - home.x) ** 2 + (tiles[index].y - home.y) ** 2
    )
    for index in (human_index, computer_index):
        tiles[index] = replace(tiles[index], structure=CAPITAL_CITY)
    return tiles, (
        Player("Human", "human", "#f7de8e", tiles[human_index]),
        Player("Computer", "computer", "#ffaeaf", tiles[computer_index]),
    )
