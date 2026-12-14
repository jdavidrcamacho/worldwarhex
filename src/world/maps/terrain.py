"""Terrain layouts available on the new-world form."""

from math import exp
from random import Random
from typing import Optional

from .hexes import COLUMNS, ROWS, Tile, hex_centers

LAND_ONLY = "Land only"
ARCHIPELAGO = "Archipelago"
TWO_CONTINENTS = "Two continents"
MAP_TYPES = (LAND_ONLY, ARCHIPELAGO, TWO_CONTINENTS)


def archipelago(rng: Random) -> set[int]:
    """Create separate, irregularly sized islands with water between them."""
    land = set()
    regions = [(column, row) for column in (4, 14, 24, 34) for row in (4, 12, 20)]
    for column, row in rng.sample(regions, rng.randint(9, 12)):
        center_x = column + rng.randint(-1, 1)
        center_y = row + rng.randint(-1, 1)
        radius_x = rng.uniform(2.1, 3.2)
        radius_y = rng.uniform(1.7, 2.4)
        for x in range(center_x - 3, center_x + 4):
            for y in range(center_y - 2, center_y + 3):
                if ((x - center_x) / radius_x) ** 2 + (
                    (y - center_y) / radius_y
                ) ** 2 <= 1:
                    land.add(x * ROWS + y)
    return land


def two_continents(rng: Random) -> set[int]:
    """Give each continent a connected interior and an irregular coast."""
    land = set()
    north = rng.randint(1, 3)
    south = ROWS - 1 - rng.randint(1, 3)
    mid_ocean = COLUMNS // 2 + rng.randint(-2, 2)
    for row in range(north, south + 1):
        taper = max(0, 4 - min(row - north, south - row))
        channel = mid_ocean + rng.randint(-1, 1)
        left_edge = 1 + taper + rng.randint(0, 2)
        left_shore = channel - 3 - taper + rng.randint(-1, 1)
        right_shore = channel + 3 + taper + rng.randint(-1, 1)
        right_edge = COLUMNS - 2 - taper - rng.randint(0, 2)
        for column in (
            *range(left_edge, left_shore + 1),
            *range(right_shore, right_edge + 1),
        ):
            land.add(column * ROWS + row)
    return land


LAND_ONLY = "Land only"
ARCHIPELAGO = "Archipelago"
TWO_CONTINENTS = "Two continents"
MAP_TYPES = (LAND_ONLY, ARCHIPELAGO, TWO_CONTINENTS)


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


def generate_terrain(rng: Random, map_type: Optional[str]) -> list[Tile]:
    """Return tiles in column order using the selected layout or default elevation field."""
    centers = hex_centers(COLUMNS, ROWS)
    if map_type == LAND_ONLY:
        land = range(len(centers))
    elif map_type == ARCHIPELAGO:
        land = archipelago(rng)
    elif map_type == TWO_CONTINENTS:
        land = two_continents(rng)
    elif map_type is None:
        land = elevation_land(rng, centers)
    else:
        raise ValueError("Choose a map type.")
    return [
        Tile(x, y, "Land" if index in land else "Sea")
        for index, (x, y) in enumerate(centers)
    ]
