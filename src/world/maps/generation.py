"""Generate terrain and place starting capitals."""

from dataclasses import replace
from math import exp
from random import Random

from ..capitals.names import CITY_NAMES
from .hexes import (
    CAPITAL_CITY,
    COLUMNS,
    ROWS,
    Tile,
    generate_land_resources,
    hex_centers,
)
from .model import Player, WorldState
from .player_setup import DEFAULT_COMPUTER, DEFAULT_PLAYER, PLAYER_COLORS, PlayerSetup


def generate_world(
    rng: Random,
    human: PlayerSetup = DEFAULT_PLAYER,
    computer: PlayerSetup = DEFAULT_COMPUTER,
) -> WorldState:
    """Generate terrain and place two capitals on distinct land tiles."""
    if human.color == computer.color:
        raise ValueError("Choose different colors for the two players.")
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
    for index in land:
        if tiles[index].structure is None:
            tiles[index] = replace(tiles[index], resources=generate_land_resources(rng))
    return WorldState(
        tiles,
        (
            Player(
                human.name,
                "human",
                PLAYER_COLORS[human.color],
                tiles[human_index],
                human_capital,
            ),
            Player(
                computer.name,
                "computer",
                PLAYER_COLORS[computer.color],
                tiles[computer_index],
                computer_capital,
            ),
        ),
    )
