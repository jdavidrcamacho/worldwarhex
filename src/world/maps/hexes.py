"""Hex tile data and staggered-grid geometry."""

from dataclasses import dataclass
from math import cos, pi, sin, sqrt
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


def hex_centers(columns: int, rows: int) -> list[tuple[float, float]]:
    """Return the centers of the staggered hex grid in column order."""
    return [
        (1.5 * column, sqrt(3) * (row + 0.5 * (column % 2)))
        for column in range(columns)
        for row in range(rows)
    ]
