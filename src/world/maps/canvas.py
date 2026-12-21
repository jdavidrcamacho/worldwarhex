"""Draw the hex map and associate canvas items with their tiles."""

import tkinter as tk
from math import atan2, pi, sin
from typing import Optional

from .hatching import CONQUEST_BANDS
from .hexes import CORNERS, Tile
from .model import WorldState
from .unit_markers import draw_capital_marker, draw_unit_marker
from .units import MapUnit
from .viewport import MapViewport

SEA = "#2d647a"
SHALLOWS = "#519b9a"
LAND = "#c8bf90"
LAND_SHADES = ("#b8b68d", "#c1ba8d", LAND, "#d0c595", "#d9cda0")
COAST = "#f4dda9"
ORDER_COLORS = {
    "move": ("#fff2c1", "#246c86", ()),
    "attack": ("#ffe0d3", "#a0273d", ()),
    "fire": ("#ffe4ba", "#9d4c17", (5, 3)),
    "deploy": ("#dcffe8", "#23634e", (4, 2)),
}


def blend(base: str, accent: str, strength: float) -> str:
    """Mix two RGB colors for subdued terrain and faction tints."""
    return "#" + "".join(
        f"{round(int(base[i : i + 2], 16) * (1 - strength) + int(accent[i : i + 2], 16) * strength):02x}"
        for i in (1, 3, 5)
    )


def draw_map(
    canvas: tk.Canvas,
    world: WorldState,
    selected_tile: Optional[Tile],
    viewport: Optional[MapViewport] = None,
    units: tuple[MapUnit, ...] = (),
    destinations: frozenset[int] = frozenset(),
    *,
    unit_selected: bool = False,
    idle_tiles: frozenset[int] = frozenset(),
    pending_conquests: tuple[tuple[int, str], ...] = (),
    targeting: str = "move",
) -> dict[int, Tile]:
    """Layer terrain, borders, orders, and units while keeping them clickable."""
    tiles, players = world.tiles, world.players
    canvas.delete("all")
    tile_items = {}
    width, height = canvas.winfo_width(), canvas.winfo_height()
    if viewport is None:
        viewport = MapViewport(tiles)
    radius, left, top = viewport.layout(width, height)
    if radius <= 0:
        return tile_items
    owners = tuple(
        province.owner_id if province else None for province in world.provinces
    )
    unit_colors = {player.player_id: player.color for player in players}
    player_numbers = {
        player.player_id: number for number, player in enumerate(players, 1)
    }
    shades = {
        owner: tuple(blend(shade, color, 0.38) for shade in LAND_SHADES)
        for owner, color in unit_colors.items()
    }
    borders = {
        owner: blend(color, "#192927", 0.33) for owner, color in unit_colors.items()
    }
    conquest_colors = {
        index: borders[controller] for index, controller in pending_conquests
    }
    grid_strength = min(0.20, max(0.0, (radius - 7) * 0.014))
    fill_outlines = {
        color: blend(color, "#274751", grid_strength)
        for colors in (*shades.values(), LAND_SHADES, (SEA, SHALLOWS))
        for color in colors
    }
    edges = []
    overlays = []

    for index, tile in enumerate(tiles):
        x, y = left + tile.x * radius, top + tile.y * radius
        if not (-radius <= x <= width + radius and -radius <= y <= height + radius):
            continue
        vertices = [(x + dx * radius, y + dy * radius) for dx, dy in CORNERS]
        adjacent = world.graph.neighbors[index]
        owner = owners[index]
        if tile.terrain == "Sea":
            fill = (
                SHALLOWS if any(tiles[i].terrain == "Land" for i in adjacent) else SEA
            )
        else:
            texture = sin(tile.x * 0.41 + tile.y * 0.22) + sin(
                tile.y * 0.64 - tile.x * 0.18
            )
            fill = shades.get(owner, LAND_SHADES)[round(texture + 2)]
            edge_neighbors = {}
            for neighbor in adjacent:
                other = tiles[neighbor]
                edge = (
                    round(atan2(other.y - tile.y, other.x - tile.x) / (pi / 3) - 0.5)
                    % 6
                )
                edge_neighbors[edge] = neighbor
                if other.terrain == "Sea":
                    edges.append(
                        (tile, vertices[edge], vertices[(edge + 1) % 6], COAST, False)
                    )
            if owner:
                for edge in range(6):
                    neighbor = edge_neighbors.get(edge)
                    if neighbor is None or owners[neighbor] != owner:
                        first, second = (
                            (x + (px - x) * 0.88, y + (py - y) * 0.88)
                            for px, py in (vertices[edge], vertices[(edge + 1) % 6])
                        )
                        edges.append((tile, first, second, borders[owner], True))

        item = canvas.create_polygon(
            vertices, fill=fill, outline=fill_outlines[fill], tags=("terrain",)
        )
        tile_items[item] = tile
        if tile.feature and radius >= 5:
            symbol, ink = {
                "Hills": ("∩", "#74421e"),
                "Forest": ("♠", "#145638"),
                "Mountain": ("▲", "#534a45"),
                "River": ("≈", "#18568b"),
            }[tile.feature]
            tile_items[
                canvas.create_text(
                    x,
                    y,
                    text=symbol,
                    fill=ink,
                    font=("TkDefaultFont", -max(7, round(radius)), "bold"),
                    tags=("feature",),
                )
            ] = tile
        if index in conquest_colors:
            for band in CONQUEST_BANDS:
                if band:
                    stripe = [(x + dx * radius, y + dy * radius) for dx, dy in band]
                    tile_items[
                        canvas.create_polygon(
                            stripe,
                            fill=conquest_colors[index],
                            tags=("pending-conquest",),
                        )
                    ] = tile
        if index in destinations:
            halo, ink, dash = ORDER_COLORS[targeting]
            overlays.append((tile, vertices, halo, ink, dash))
        if tile is selected_tile and not unit_selected:
            overlays.append((tile, vertices, "#fff9e6", "#202e31", ()))

    for tile, first, second, color, territory in edges:
        item = canvas.create_line(
            *first,
            *second,
            fill=color,
            width=max(1, min(3, radius * (0.18 if territory else 0.11))),
            capstyle="round",
            tags=("territory-border" if territory else "coast",),
        )
        tile_items[item] = tile
    for tile, vertices, halo, ink, dash in overlays:
        for color, stroke, pattern in ((halo, 4, ()), (ink, 2, dash)):
            item = canvas.create_polygon(
                vertices,
                fill="",
                outline=color,
                width=stroke,
                dash=pattern,
                tags=("order-overlay",),
            )
            tile_items[item] = tile

    for player in players:
        tile = player.start
        x, y = left + tile.x * radius, top + tile.y * radius
        if -radius <= x <= width + radius and -radius <= y <= height + radius:
            owner = owners[world.graph.index(tile)]
            color = unit_colors.get(owner, "#687778")
            name = player.capital_name
            if owner in player_numbers:
                name = f"{player_numbers[owner]} · {name}"
            for item in draw_capital_marker(canvas, x, y, radius, name, color):
                tile_items[item] = tile
    for unit in units:
        tile = tiles[unit.tile_index]
        x, y = left + tile.x * radius, top + tile.y * radius
        if -radius <= x <= width + radius and -radius <= y <= height + radius:
            for item in draw_unit_marker(
                canvas,
                unit.kind,
                x,
                y,
                max(4, radius * 0.52),
                unit_colors[unit.controller],
                player_number=player_numbers[unit.controller],
                name=unit.name,
                idle=unit.tile_index in idle_tiles,
                selected=unit_selected and tile is selected_tile,
                health=unit.health / unit.spec.max_health,
            ):
                tile_items[item] = tile
    # Keep every unit selectable even where nearby name labels overlap.
    canvas.tag_raise("unit-square")
    return tile_items
