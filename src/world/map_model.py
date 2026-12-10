"""Map data and procedural terrain generation."""

from dataclasses import dataclass, replace
from math import cos, exp, pi, sin, sqrt
from random import Random
from typing import Optional

COLUMNS, ROWS = 23, 15
CAPITAL_CITY = "Capital City"
CORNERS = tuple((cos(pi * i / 3), sin(pi * i / 3)) for i in range(6))


@dataclass(frozen=True)
class Tile:
    x: float
    y: float
    terrain: str
    coast_start: int = 0
    structure: Optional[str] = None


@dataclass(frozen=True)
class Player:
    name: str
    controller: str
    color: str
    start: Tile


WorldState = tuple[list[Tile], tuple[Player, Player]]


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

    centers = [
        (1.5 * column, sqrt(3) * (row + 0.5 * (column % 2)))
        for column in range(COLUMNS)
        for row in range(ROWS)
    ]
    heights = [elevation(x, y) for x, y in centers]
    ranked = sorted(heights)
    sea_level = ranked[len(ranked) * 45 // 100]
    land_level = ranked[len(ranked) * 65 // 100]

    tiles = []
    for (x, y), height in zip(centers, heights):
        if height < sea_level:
            tiles.append(Tile(x, y, "Sea"))
        elif height >= land_level:
            tiles.append(Tile(x, y, "Land"))
        else:
            # Pick the diameter whose land-facing half points uphill.
            coast_start = max(
                range(6),
                key=lambda i: elevation(
                    x + CORNERS[(i + 1) % 6][0] + CORNERS[(i + 2) % 6][0],
                    y + CORNERS[(i + 1) % 6][1] + CORNERS[(i + 2) % 6][1],
                ),
            )
            tiles.append(Tile(x, y, "Coast", coast_start))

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
