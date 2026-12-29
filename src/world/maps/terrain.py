"""Terrain layouts available on the new-world form."""

from math import atan2, ceil, exp, sin, tau
from random import Random
from typing import Optional

from . import layouts
from .hexes import COLUMNS, ROWS, SUPPORTED_MAP_SIZES, Tile, hex_centers
from .player_setup import MAX_PLAYERS

LAND_ONLY = "Land"
ARCHIPELAGO = "Archipelago"
TWO_CONTINENTS = "Two continents"
PANGAEA = "Pangaea"
INLAND_SEA = "Inland sea"
RANDOM = "Random"
FOUR_CONTINENTS = "Four continents"
MEDITERRANEAN = "Mediterranean"
ASYMMETRICAL = "Asymmetrical"
CUSTOM = "Custom"
BOTTLENECK = "Bottleneck"
FJORDS = "Fjords"
LAKES = "Lakes"
RING = "Ring"
THREE_CONTINENTS = "Three continents"
MAP_TYPES = (
    ARCHIPELAGO,
    ASYMMETRICAL,
    BOTTLENECK,
    CUSTOM,
    FJORDS,
    FOUR_CONTINENTS,
    INLAND_SEA,
    LAKES,
    LAND_ONLY,
    MEDITERRANEAN,
    PANGAEA,
    RANDOM,
    RING,
    THREE_CONTINENTS,
    TWO_CONTINENTS,
)


def irregular_oval(
    rng: Random, columns: int, rows: int, radius_x: float, radius_y: float
) -> set[int]:
    """Draw a connected footprint within the map border with a seeded shoreline."""
    center_x = rng.uniform(0.47, 0.53)
    center_y = rng.uniform(0.47, 0.53)
    bend = rng.uniform(0, tau)
    coast = rng.uniform(0, tau)
    footprint = set()
    for column in range(1, columns - 1):
        x = (column / (columns - 1) - center_x) / radius_x
        for row in range(1, rows - 1):
            y = ((row + 0.5 * (column % 2)) / (rows - 0.5) - center_y) / radius_y
            angle = atan2(y, x)
            edge = 1 + 0.12 * sin(3 * angle + bend) + 0.06 * sin(7 * angle + coast)
            if x * x + y * y <= edge * edge:
                footprint.add(column * rows + row)
    return footprint


def archipelago(rng: Random, columns: int = COLUMNS, rows: int = ROWS) -> set[int]:
    """Create separate, irregularly sized islands with water between them."""
    land = set()
    scale_x = (columns - 1) / (COLUMNS - 1)
    scale_y = (rows - 1) / (ROWS - 1)
    regions = [(column, row) for column in (4, 14, 24, 34) for row in (4, 12, 20)]
    for column, row in rng.sample(regions, rng.randint(9, 12)):
        center_x = round((column + rng.randint(-1, 1)) * scale_x)
        center_y = round((row + rng.randint(-1, 1)) * scale_y)
        radius_x = rng.uniform(2.1, 3.2) * scale_x
        radius_y = rng.uniform(1.7, 2.4) * scale_y
        for x in range(
            max(0, ceil(center_x - radius_x)),
            min(columns, int(center_x + radius_x) + 1),
        ):
            for y in range(
                max(0, ceil(center_y - radius_y)),
                min(rows, int(center_y + radius_y) + 1),
            ):
                if ((x - center_x) / radius_x) ** 2 + (
                    (y - center_y) / radius_y
                ) ** 2 <= 1:
                    land.add(x * rows + y)
    return land


def two_continents(rng: Random, columns: int = COLUMNS, rows: int = ROWS) -> set[int]:
    """Give each continent a connected interior and an irregular coast."""
    land = set()
    scale_x = (columns - 1) / (COLUMNS - 1)
    scale_y = (rows - 1) / (ROWS - 1)
    north = round(rng.randint(1, 3) * scale_y)
    south = rows - 1 - round(rng.randint(1, 3) * scale_y)
    mid_ocean = COLUMNS // 2 + rng.randint(-2, 2)
    ocean_column = round(mid_ocean * scale_x)
    for row in range(north, south + 1):
        taper = max(0, 4 - round(min(row - north, south - row) / scale_y))
        channel = mid_ocean + rng.randint(-1, 1)
        left_edge = 1 + taper + rng.randint(0, 2)
        left_shore = round((channel - 3 - taper + rng.randint(-1, 1)) * scale_x)
        right_shore = round((channel + 3 + taper + rng.randint(-1, 1)) * scale_x)
        right_edge = COLUMNS - 2 - taper - rng.randint(0, 2)
        for column in (
            *range(round(left_edge * scale_x), min(left_shore + 1, ocean_column)),
            *range(max(right_shore, ocean_column + 1), round(right_edge * scale_x) + 1),
        ):
            land.add(column * rows + row)
    return land


def elevation_land(rng: Random, centers: list[tuple[float, float]]) -> set[int]:
    """Return land indices by sampling overlapping hills and applying a sea-level cutoff."""
    # Overlapping hills give adjacent hexes related elevations.
    hills = [
        (rng.uniform(0, 33), rng.uniform(0, 25), rng.uniform(2, 5)) for _ in range(9)
    ]

    def elevation(x: float, y: float) -> float:
        """Sum the contributions of the generated hills at one sample point."""
        return sum(
            exp(-((x - hx) ** 2 + (y - hy) ** 2) / spread**2)
            for hx, hy, spread in hills
        )

    # Sample the same elevation field more densely across the larger grid.
    scale_x = 33 / centers[-1][0]
    scale_y = 25 / max(y for _, y in centers)
    heights = [elevation(x * scale_x, y * scale_y) for x, y in centers]
    ranked = sorted(heights)
    sea_level = ranked[len(ranked) * 55 // 100]
    return {index for index, height in enumerate(heights) if height >= sea_level}


def generate_terrain(
    rng: Random,
    map_type: Optional[str],
    size: tuple[int, int] = (COLUMNS, ROWS),
    *,
    land_percent: int = 50,
    players: int = MAX_PLAYERS,
) -> list[Tile]:
    """Return tiles in column order using the selected layout or default elevation field."""
    if size not in SUPPORTED_MAP_SIZES:
        raise ValueError("Choose a map size.")
    columns, rows = size
    centers = hex_centers(columns, rows)
    if map_type == LAND_ONLY:
        land = range(len(centers))
    elif map_type == PANGAEA:
        land = irregular_oval(rng, columns, rows, 0.43, 0.41)
    elif map_type == INLAND_SEA:
        sea = irregular_oval(rng, columns, rows, 0.34, 0.32)
        land = set(range(len(centers))) - sea
    elif map_type == ARCHIPELAGO:
        land = archipelago(rng, columns, rows)
    elif map_type == TWO_CONTINENTS:
        land = two_continents(rng, columns, rows)
    elif map_type == RANDOM:
        land = {i for i in range(len(centers)) if rng.random() < 0.5}
        if len(land) < MAX_PLAYERS:
            # Even an exceptionally watery map needs enough land for every capital.
            land.update(rng.sample(range(len(centers)), MAX_PLAYERS))
    elif map_type == FOUR_CONTINENTS:
        land = layouts.four_continents(rng, columns, rows)
    elif map_type == MEDITERRANEAN:
        land = layouts.mediterranean(rng, columns, rows)
    elif map_type == ASYMMETRICAL:
        land = layouts.fractal(rng, columns, rows)
    elif map_type == CUSTOM:
        land = layouts.custom(rng, columns, rows, land_percent, players)
    elif map_type == BOTTLENECK:
        land = layouts.bottleneck(rng, columns, rows)
    elif map_type == FJORDS:
        land = layouts.fjords(rng, columns, rows)
    elif map_type == LAKES:
        land = layouts.lakes(rng, columns, rows)
    elif map_type == RING:
        land = layouts.ring(rng, columns, rows)
    elif map_type == THREE_CONTINENTS:
        land = layouts.three_continents(rng, columns, rows)
    elif map_type is None:
        land = elevation_land(rng, centers)
    else:
        raise ValueError("Choose a map type.")
    return [
        Tile(x, y, "Land" if index in land else "Sea")
        for index, (x, y) in enumerate(centers)
    ]
