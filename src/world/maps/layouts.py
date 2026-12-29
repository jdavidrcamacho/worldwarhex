"""Additional seeded land masks and balanced starting positions."""

from math import atan2, cos, hypot, sin, tau
from random import Random


def bottleneck(rng: Random, columns: int, rows: int) -> set[int]:
    """Join two broad regions with a single-hex land crossing."""
    waist = columns // 2
    crossing = rng.randint(rows * 2 // 5, rows * 3 // 5)
    land = set()
    for x in range(1, columns - 1):
        # Both shores converge on the same row at the crossing.
        width = min(
            1,
            abs(x - waist) / (columns * 0.21),
            x / (columns * 0.12),
            (columns - 1 - x) / (columns * 0.12),
        )
        north = crossing - round(width * (crossing - 1) * rng.uniform(0.8, 1))
        south = crossing + round(width * (rows - 2 - crossing) * rng.uniform(0.8, 1))
        land.update(x * rows + y for y in range(north, south + 1))
    return land


def fjords(rng: Random, columns: int, rows: int) -> set[int]:
    """Cut alternating deep inlets into a connected coastal mainland."""
    north = [rng.randint(1, max(2, rows // 7)) for _ in range(columns)]
    south = [rng.randint(1, max(2, rows // 7)) for _ in range(columns)]
    spacing = max(4, columns // 10)
    for i, x in enumerate(range(3, columns - spacing // 2 - 1, spacing)):
        shore = south if i % 2 else north
        # Leave at least one full column of land between opposing inlets.
        center = x + rng.randint(0, 1)
        depth = rng.randint(rows // 2, rows * 2 // 3)
        width = rng.randint(1, spacing // 2)
        for offset in range(width):
            shore[center + offset] = depth - offset * depth // (2 * width)
    return {
        x * rows + y
        for x in range(1, columns - 1)
        for y in range(north[x], rows - south[x])
    }


def lakes(rng: Random, columns: int, rows: int) -> set[int]:
    """Scatter enclosed lakes, leaving land corridors between their shores."""
    land = set(range(columns * rows))
    across, down = max(3, columns // 10), max(2, rows // 9)
    for i in range(across):
        for j in range(down):
            left, right = i * columns // across, (i + 1) * columns // across
            top, bottom = j * rows // down, (j + 1) * rows // down
            cx = left + (right - left) * rng.uniform(0.32, 0.68)
            cy = top + (bottom - top) * rng.uniform(0.32, 0.68)
            rx = (right - left) * rng.uniform(0.18, 0.38)
            ry = (bottom - top) * rng.uniform(0.18, 0.38)
            for x in range(left + 1, right - 1):
                for y in range(top + 1, bottom - 1):
                    if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1:
                        land.remove(x * rows + y)
    return land


def ring(rng: Random, columns: int, rows: int) -> set[int]:
    """Wrap a continuous belt of land around an isolated inner sea."""
    inner, outer = rng.uniform(0, tau), rng.uniform(0, tau)
    land = set()
    for x in range(1, columns - 1):
        dx = 2 * x / (columns - 1) - 1
        for y in range(1, rows - 1):
            dy = 2 * (y + 0.5 * (x % 2)) / (rows - 0.5) - 1
            angle = atan2(dy, dx)
            lagoon = 0.48 + 0.06 * sin(4 * angle + inner)
            ocean = 0.91 + 0.05 * sin(7 * angle + outer)
            if lagoon <= hypot(dx, dy) <= ocean:
                land.add(x * rows + y)
    return land


def three_continents(rng: Random, columns: int, rows: int) -> set[int]:
    """Separate one long continent and two shorter ones with branching straits."""
    split = round(rng.uniform(0.34, 0.42) * columns)
    bend = rng.uniform(0, tau)
    mirror = rng.choice((True, False))
    land = set()
    for x in range(1, columns - 1):
        if abs(x - split) <= max(1, columns // 30):
            continue
        north = rng.randint(1, max(2, rows // 8))
        south = rows - rng.randint(1, max(2, rows // 8))
        branch = rows * (0.5 + 0.08 * sin(tau * x / columns + bend))
        column = columns - 1 - x if mirror else x
        for y in range(north, south):
            if x > split and abs(y - branch) <= max(1, rows // 20):
                continue
            land.add(column * rows + y)
    return land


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
