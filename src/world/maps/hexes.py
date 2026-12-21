"""Hex tile data and staggered-grid geometry."""

from dataclasses import dataclass
from math import cos, isclose, pi, sin, sqrt
from random import Random
from typing import Optional

from ..capitals.resources import ENERGY_PER_FACTORY, CapitalResources

COLUMNS, ROWS = 39, 25
MAP_SIZES = ((28, 18), (COLUMNS, ROWS), (56, 36), (78, 50))
SUPPORTED_MAP_SIZES = (*MAP_SIZES, (20, 20), (50, 50), (80, 80))
LAND_RESOURCE_LIMIT = 1000
DEFENCE_BONUS = {
    "Hills": {"infantry": 10, "tank": 5, "artillery": 5},
    "Forest": {"infantry": 20, "tank": 5, "artillery": 10},
    "River": {"infantry": 15, "tank": 5, "artillery": 10},
    "Mountain": {"infantry": 30, "tank": 5, "artillery": 15},
}
CAPITAL_CITY = "Capital City"
CORNERS = tuple((cos(pi * i / 3), sin(pi * i / 3)) for i in range(6))


@dataclass(frozen=True)
class Tile:
    """Describe a hex center in map units, its terrain, and any fixed structure."""

    x: float
    y: float
    terrain: str
    structure: Optional[str] = None
    feature: Optional[str] = None


def generate_land_resources(rng: Random) -> CapitalResources:
    """Generate ordinary land stats within the available food and energy."""
    food = rng.randint(0, LAND_RESOURCE_LIMIT)
    energy = rng.randint(0, LAND_RESOURCE_LIMIT)
    return CapitalResources(
        manpower=rng.randint(0, food),
        food=food,
        energy=energy,
        factories=rng.randint(0, energy // ENERGY_PER_FACTORY),
    )


def are_adjacent(first: Tile, second: Tile) -> bool:
    """Return whether two hexes share an edge."""
    return isclose((first.x - second.x) ** 2 + (first.y - second.y) ** 2, 3.0)


def hex_centers(columns: int, rows: int) -> list[tuple[float, float]]:
    """Return the centers of the staggered hex grid in column order."""
    return [
        (1.5 * column, sqrt(3) * (row + 0.5 * (column % 2)))
        for column in range(columns)
        for row in range(rows)
    ]
