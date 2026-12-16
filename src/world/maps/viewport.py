"""Fit, zoom, and pan the hex map in a resizable canvas."""

from math import sqrt

from .hexes import Tile

ZOOM_STEP = 1.2
MAX_ZOOM = 4.0
MAP_PADDING = 24


class MapViewport:
    """Keep the viewport's center offset in map units across window resizes."""

    def __init__(self, tiles: list[Tile]) -> None:
        """Compute map extents from a nonempty tile list and start in the fitted view."""
        self.map_width = max(tile.x for tile in tiles) + 2
        self.map_height = max(tile.y for tile in tiles) + sqrt(3)
        self.reset()

    def reset(self) -> None:
        """Restore the fitted zoom and center the map."""
        self.zoom = 1.0
        self.offset_x = self.offset_y = 0.0

    def center_on(self, tile: Tile) -> None:
        """Focus a tile at the current zoom, subject to the usual layout bounds."""
        self.offset_x = self.map_width / 2 - 1 - tile.x
        self.offset_y = self.map_height / 2 - sqrt(3) / 2 - tile.y

    def radius(self, width: int, height: int) -> float:
        """Return the hex radius in pixels for the current zoom and canvas size."""
        return self.zoom * min(
            (width - MAP_PADDING) / self.map_width,
            (height - MAP_PADDING) / self.map_height,
        )

    def layout(self, width: int, height: int) -> tuple[float, float, float]:
        """Return the radius and pixel origin, clamping the stored pan to map bounds."""
        radius = self.radius(width, height)
        if radius <= 0:
            return radius, 0.0, 0.0
        limit_x = max(0.0, (self.map_width - (width - MAP_PADDING) / radius) / 2)
        limit_y = max(0.0, (self.map_height - (height - MAP_PADDING) / radius) / 2)
        offset_x = max(-limit_x, min(limit_x, self.offset_x))
        offset_y = max(-limit_y, min(limit_y, self.offset_y))
        left = width / 2 + radius * (1 - self.map_width / 2 + offset_x)
        top = height / 2 + radius * (sqrt(3) / 2 - self.map_height / 2 + offset_y)
        # Keep future drags based on the position actually shown.
        self.offset_x, self.offset_y = offset_x, offset_y
        return radius, left, top

    def zoom_at(
        self, x: float, y: float, width: int, height: int, factor: float
    ) -> None:
        """Zoom around the pointer while keeping map edges reachable."""
        old_radius = self.radius(width, height)
        if old_radius <= 0:
            return
        self.zoom = min(MAX_ZOOM, max(1.0, self.zoom * factor))
        if self.zoom == 1.0:
            self.reset()
        else:
            scale_change = 1 / self.radius(width, height) - 1 / old_radius
            self.offset_x += (x - width / 2) * scale_change
            self.offset_y += (y - height / 2) * scale_change

    def pan(self, dx: int, dy: int, width: int, height: int) -> None:
        """Translate a pixel drag to a pan offset in map units."""
        radius = self.radius(width, height)
        if radius > 0:
            self.offset_x += dx / radius
            self.offset_y += dy / radius
