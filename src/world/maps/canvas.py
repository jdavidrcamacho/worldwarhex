"""Draw the hex map and associate canvas items with their tiles."""

import tkinter as tk
from typing import Optional

from .hatching import CONQUEST_BANDS
from .hexes import CORNERS, Tile
from .model import WorldState
from .unit_markers import draw_unit_marker
from .units import MapUnit
from .viewport import MapViewport

SEA = "#7ec7c5"
LAND = "#f3dbac"
GRID = "#688e8b"


def draw_map(
    canvas: tk.Canvas,
    world: WorldState,
    selected_tile: Optional[Tile],
    viewport: Optional[MapViewport] = None,
    units: tuple[MapUnit, ...] = (),
    destinations: frozenset[int] = frozenset(),
    *,
    unit_selected: bool = False,
    pending_conquests: tuple[tuple[int, str], ...] = (),
    attack_targeting: bool = False,
) -> dict[int, Tile]:
    """Redraw the map and return the tile associated with each canvas item."""
    tiles, players = world.tiles, world.players
    canvas.delete("all")
    tile_items = {}
    width, height = canvas.winfo_width(), canvas.winfo_height()
    if viewport is None:
        viewport = MapViewport(tiles)
    radius, left, top = viewport.layout(width, height)
    if radius <= 0:
        return tile_items
    territory_colors = {
        tile: player.color
        for player in players
        for tile in world.controlled_tiles(player)
    }
    unit_colors = {player.player_id: player.color for player in players}
    conquest_colors = {
        index: unit_colors[controller] for index, controller in pending_conquests
    }
    selected_vertices = None
    highlighted = []
    for index, tile in enumerate(tiles):
        x, y = left + tile.x * radius, top + tile.y * radius
        if not (-radius <= x <= width + radius and -radius <= y <= height + radius):
            continue
        vertices = [(x + dx * radius, y + dy * radius) for dx, dy in CORNERS]
        fill = territory_colors.get(tile, LAND if tile.terrain == "Land" else SEA)
        tile_items[canvas.create_polygon(vertices, fill=fill)] = tile
        if index in conquest_colors:
            for band in CONQUEST_BANDS:
                if band:
                    stripe = [(x + dx * radius, y + dy * radius) for dx, dy in band]
                    tile_items[
                        canvas.create_polygon(stripe, fill=conquest_colors[index])
                    ] = tile
        tile_items[canvas.create_polygon(vertices, fill="", outline=GRID)] = tile
        if index in destinations:
            highlighted.append((tile, vertices))
        if tile is selected_tile and not unit_selected:
            selected_vertices = vertices

    for tile, vertices in highlighted:
        outline = canvas.create_polygon(
            vertices,
            fill="",
            outline="#b73246" if attack_targeting else "#007963",
            width=2,
        )
        tile_items[outline] = tile

    if selected_vertices is not None:
        outline = canvas.create_polygon(
            selected_vertices, fill="", outline="#264d56", width=2
        )
        tile_items[outline] = selected_tile

    for player in players:
        x = left + player.start.x * radius
        y = top + player.start.y * radius
        size = radius * 0.63
        marker = canvas.create_oval(
            x - size, y - size, x + size, y + size, fill="#172429", outline=GRID
        )
        label = canvas.create_text(
            x,
            y,
            text=player.name[0],
            fill="#ffffff",
            font=("TkDefaultFont", -max(5, round(radius * 0.9)), "bold"),
        )
        tile_items[marker] = player.start
        tile_items[label] = player.start
    for unit in units:
        tile = tiles[unit.tile_index]
        x, y = left + tile.x * radius, top + tile.y * radius
        if -radius <= x <= width + radius and -radius <= y <= height + radius:
            for item in draw_unit_marker(
                canvas,
                unit.kind,
                x,
                y,
                radius * 0.45,
                unit_colors[unit.controller],
                selected=unit_selected and tile is selected_tile,
            ):
                tile_items[item] = tile
    return tile_items
