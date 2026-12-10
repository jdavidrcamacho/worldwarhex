"""Draw the hex map and associate canvas items with their tiles."""

from math import sqrt
import tkinter as tk
from typing import Optional

from .map_model import COLUMNS, CORNERS, ROWS, Player, Tile

SEA = "#285978"
LAND = "#91af72"
GRID = "#243e43"


def draw_map(
    canvas: tk.Canvas,
    tiles: list[Tile],
    players: tuple[Player, Player],
    selected_tile: Optional[Tile],
) -> dict[int, Tile]:
    """Redraw the map and return the tile associated with each canvas item."""
    canvas.delete("all")
    tile_items = {}
    width, height = canvas.winfo_width(), canvas.winfo_height()
    map_width = 1.5 * (COLUMNS - 1) + 2
    map_height = sqrt(3) * (ROWS + 0.5)
    radius = min((width - 24) / map_width, (height - 24) / map_height)
    if radius <= 0:
        return tile_items
    left = (width - map_width * radius) / 2 + radius
    top = (height - map_height * radius) / 2 + sqrt(3) * radius / 2

    selected_vertices = None
    for tile in tiles:
        x, y = left + tile.x * radius, top + tile.y * radius
        vertices = [(x + dx * radius, y + dy * radius) for dx, dy in CORNERS]
        fill = LAND if tile.terrain == "Land" else SEA
        tile_items[canvas.create_polygon(vertices, fill=fill)] = tile
        if tile.terrain == "Coast":
            half = [vertices[(tile.coast_start + i) % 6] for i in range(4)]
            tile_items[canvas.create_polygon(half, fill=LAND)] = tile
        tile_items[canvas.create_polygon(vertices, fill="", outline=GRID)] = tile
        if tile is selected_tile:
            selected_vertices = vertices

    if selected_vertices is not None:
        outline = canvas.create_polygon(selected_vertices, fill="", outline="#f7f3d9", width=2)
        tile_items[outline] = selected_tile

    for player in players:
        x = left + player.start.x * radius
        y = top + player.start.y * radius
        size = radius * 0.53
        marker = canvas.create_oval(
            x - size, y - size, x + size, y + size, fill=player.color, outline=GRID
        )
        label = canvas.create_text(
            x, y, text=player.name[0], fill="#172429",
            font=("TkDefaultFont", max(8, round(radius * 0.55)), "bold"),
        )
        tile_items[marker] = player.start
        tile_items[label] = player.start
    return tile_items
