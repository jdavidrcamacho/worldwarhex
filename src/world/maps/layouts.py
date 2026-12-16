"""Additional seeded land masks and balanced starting positions."""

from math import cos, sin, tau
from random import Random


def four_continents(rng: Random, columns: int, rows: int) -> set[int]:
    """Leave crossing ocean channels between four irregular coasts."""
    return {
        x * rows + y
        for x in range(1, columns - 1)
        for y in range(1, rows - 1)
        if abs(x - (columns - 1) / 2) > 1.5
        and abs(y - (rows - 1) / 2) > rng.uniform(1, 2)
    }


def mediterranean(rng: Random, columns: int, rows: int) -> set[int]:
    """Join three inland basins with narrow navigable straits."""
    sea = set()
    for x in range(2, columns - 2):
        width = (
            1
            if x in (columns // 3, 2 * columns // 3)
            else rng.randint(rows // 5, rows // 3)
        )
        sea.update(x * rows + y for y in range(rows // 2 - width, rows // 2 + width))
    return set(range(columns * rows)) - sea


def fractal(rng: Random, columns: int, rows: int) -> set[int]:
    """Combine smooth noise at four scales and submerge the lower half."""
    heights = [0.0] * (columns * rows)
    for scale, weight in ((12, 1), (6, 0.65), (3, 0.45), (1, 0.32)):
        grid = [
            [rng.random() for _ in range(rows // scale + 2)]
            for _ in range(columns // scale + 2)
        ]
        for i in range(len(heights)):
            x, y = divmod(i, rows)
            a, b = x // scale, y // scale
            u, v = x % scale / scale, y % scale / scale
            heights[i] += weight * (
                (1 - u) * ((1 - v) * grid[a][b] + v * grid[a][b + 1])
                + u * ((1 - v) * grid[a + 1][b] + v * grid[a + 1][b + 1])
            )
    return set(
        sorted(range(len(heights)), key=heights.__getitem__)[len(heights) // 2 :]
    )


def ring_sites(columns: int, rows: int, count: int) -> list[int]:
    """Evenly space seats around a central plain."""
    sites = []
    for seat in range(count):
        angle = tau * seat / count
        x = round((columns - 1) * (0.5 + 0.32 * cos(angle)))
        y = round((rows - 1) * (0.5 + 0.32 * sin(angle)))
        sites.append(x * rows + y)
    return sites


def custom(
    rng: Random, columns: int, rows: int, percent: int, players: int
) -> set[int]:
    """Reserve three connected hexes per seat and sample the rest exactly."""
    if type(percent) is not int or not 5 <= percent <= 100:
        raise ValueError("Choose a land percentage between 5 and 100.")
    land = {i + d for i in ring_sites(columns, rows, players) for d in (-1, 0, 1)}
    count = round(columns * rows * percent / 100)
    remaining = [i for i in range(columns * rows) if i not in land]
    land.update(rng.sample(remaining, count - len(land)))
    return land
