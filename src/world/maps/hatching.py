"""Diagonal bands clipped to a unit-sized hex."""

from .hexes import CORNERS


def clip_diagonal(
    points: tuple[tuple[float, float], ...], boundary: float, side: int
) -> tuple[tuple[float, float], ...]:
    """Keep the vertices on one side of the line x + y = boundary."""
    clipped = []
    for (x1, y1), (x2, y2) in zip(points[-1:] + points[:-1], points):
        first = x1 + y1 - boundary
        second = x2 + y2 - boundary
        inside_first = first * side >= 0
        inside_second = second * side >= 0
        if inside_first != inside_second:
            portion = first / (first - second)
            clipped.append((x1 + (x2 - x1) * portion, y1 + (y2 - y1) * portion))
        if inside_second:
            clipped.append((x2, y2))
    return tuple(clipped)


CONQUEST_BANDS = tuple(
    clip_diagonal(clip_diagonal(CORNERS, band * 0.36 - 0.08, 1), band * 0.36 + 0.08, -1)
    for band in range(-4, 5)
)
