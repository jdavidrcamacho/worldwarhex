"""Generate terrain and place starting capitals."""

from dataclasses import replace
from math import exp
from random import Random

from ..capitals.names import CITY_NAMES
from .hexes import CAPITAL_CITY, COLUMNS, ROWS, Tile, hex_centers
from .model import Player, WorldState


def generate_world(rng: Random) -> WorldState:
    """Generate terrain and place two capitals on distinct land tiles."""
    # Overlapping hills give adjacent hexes related elevations.
    hills = [
        (rng.uniform(0, 33), rng.uniform(0, 25), rng.uniform(2, 5)) for _ in range(9)
    ]

    def elevation(x: float, y: float) -> float:
        return sum(
            exp(-((x - hx) ** 2 + (y - hy) ** 2) / spread**2)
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
        land,
        key=lambda index: (
            (tiles[index].x - home.x) ** 2 + (tiles[index].y - home.y) ** 2
        ),
    )
    for index in (human_index, computer_index):
        tiles[index] = replace(tiles[index], structure=CAPITAL_CITY)
    human_capital, computer_capital = rng.sample(CITY_NAMES, 2)
    return WorldState(
        tiles,
        (
            Player("Human", "human", "#f7de8e", tiles[human_index], human_capital),
            Player(
                "Computer",
                "computer",
                "#ffaeaf",
                tiles[computer_index],
                computer_capital,
            ),
        ),
    )
