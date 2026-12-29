"""Draw the hex map and associate canvas items with their tiles."""

import tkinter as tk
from math import sin
from typing import Optional

from .display import Display, details, overlay, threats
from .hatching import CONQUEST_BANDS
from .hexes import CORNERS, Tile
from .model import WorldState
from .unit_markers import draw_capital_marker, draw_name_label, draw_unit_marker
from .units import MapUnit
from .viewport import MapViewport

SEA = "#2d647a"
SHELF = "#397e91"
SHALLOWS = "#519b9a"
LAND = "#c8bf90"
LAND_SHADES = ("#b8b68d", "#c1ba8d", LAND, "#d0c595", "#d9cda0")
COAST = "#f4dda9"
NEUTRAL_CAPITAL = "#687778"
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
    display: Optional[Display] = None,
    targeting: str = "move",
) -> dict[int, Tile]:
    """Layer terrain, borders, orders, and units while keeping them clickable."""
    display = display or Display()
    viewport = viewport or MapViewport(world.tiles)
    layout = viewport.layout(canvas.winfo_width(), canvas.winfo_height())
    tile_items = draw_terrain(
        canvas,
        world,
        layout,
        display,
        pending_conquests,
        selected_tile=None if unit_selected else selected_tile,
        destinations=destinations,
        targeting=targeting,
    )
    if display.mode != "Terrain" and layout[0] > 0:
        tile_items.update(
            draw_markers(
                canvas,
                world,
                layout,
                display,
                units,
                selected_tile=selected_tile if unit_selected else None,
                idle_tiles=idle_tiles,
            )
        )
    return tile_items


def draw_terrain(
    canvas: tk.Canvas,
    world: WorldState,
    layout: tuple[float, float, float],
    display: Display,
    pending_conquests: tuple[tuple[int, str], ...],
    *,
    selected_tile: Optional[Tile] = None,
    destinations: frozenset[int] = frozenset(),
    targeting: str = "move",
    full_map: bool = False,
) -> dict[int, Tile]:
    """Draw the landscape, including offscreen hexes when playback will pan it."""
    mode = display.mode
    physical = mode == "Terrain"
    danger = threats(world) if mode == "Threat" else set()
    tiles, players = world.tiles, world.players
    canvas.delete("all")
    tile_items = {}
    width, height = canvas.winfo_width(), canvas.winfo_height()
    radius, left, top = layout
    if radius <= 0:
        return tile_items
    owners = tuple(
        province.owner_id if province else None for province in world.provinces
    )
    unit_colors = display.colors(players)
    tint = {"Political": 0.72, "Terrain": 0, "Military": 0.16}.get(
        mode, display.tint / 100
    )
    shades = {
        owner: tuple(blend(shade, color, tint) for shade in LAND_SHADES)
        for owner, color in unit_colors.items()
    }
    borders = border_colors(unit_colors)
    conquest_colors = {
        index: borders[controller] for index, controller in pending_conquests
    }
    grid_strength = min(0.14, max(0.0, (radius - 7) * 0.014))
    if not display.grid:
        grid_strength = 0
    fill_outlines = {
        color: blend(color, "#274751", grid_strength)
        for colors in (*shades.values(), LAND_SHADES, (SEA, SHALLOWS, SHELF))
        for color in colors
    }
    piers = []
    edges = []
    overlays = []

    for index, tile in enumerate(tiles):
        x, y = left + tile.x * radius, top + tile.y * radius
        if not full_map and not (
            -radius <= x <= width + radius and -radius <= y <= height + radius
        ):
            continue
        vertices = [(x + dx * radius, y + dy * radius) for dx, dy in CORNERS]
        adjacent = world.graph.neighbors[index]
        owner = owners[index]
        if tile.terrain == "Sea":
            fill = (
                SHALLOWS
                if index in world.graph.coasts
                else SHELF
                if any(n in world.graph.coasts for n in adjacent)
                else SEA
            )
        else:
            texture = sin(tile.x * 0.41 + tile.y * 0.22) + sin(
                tile.y * 0.64 - tile.x * 0.18
            )
            fill = shades.get(owner, LAND_SHADES)[round(texture + 2)]
            if (
                owner
                and radius >= 21
                and index in world.graph.coasts
                and mode in ("Standard", "Infrastructure")
            ):
                sea = next(tiles[n] for n in adjacent if tiles[n].terrain == "Sea")
                dx, dy = (sea.x - tile.x) * radius, (sea.y - tile.y) * radius
                piers.append((tile, x, y, dx, dy))
            edge_neighbors = world.graph.edge_neighbors[index]
            for edge, neighbor in edge_neighbors.items():
                if tiles[neighbor].terrain == "Sea":
                    edges.append(
                        (tile, vertices[edge], vertices[(edge + 1) % 6], COAST, False)
                    )
            if owner and not physical:
                for edge in range(6):
                    neighbor = edge_neighbors.get(edge)
                    if neighbor is None or owners[neighbor] != owner:
                        first, second = (
                            (x + (px - x) * 0.88, y + (py - y) * 0.88)
                            for px, py in (vertices[edge], vertices[(edge + 1) % 6])
                        )
                        edges.append((tile, first, second, borders[owner], True))

        if mode in ("Economic", "Infrastructure", "Threat", "Supply"):
            fill = overlay(world, index, mode, danger) or fill
        item = canvas.create_polygon(
            vertices,
            fill=fill,
            outline=fill_outlines.get(fill, fill),
            tags=("terrain",),
        )
        tile_items[item] = tile
        if radius >= 21 and mode in ("Standard", "Terrain", "Infrastructure"):
            details(
                canvas,
                tile,
                x,
                y,
                radius,
                index,
                None if physical else world.provinces[index],
                tile.terrain == "Land" and texture > 0.85,
            )
        if tile.feature and radius >= 5 and mode not in ("Military", "Political"):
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
        if index in conquest_colors and not physical:
            for item in draw_claim(canvas, tile, layout, conquest_colors[index]):
                tile_items[item] = tile
        if index in destinations:
            halo, ink, dash = ORDER_COLORS[targeting]
            overlays.append((tile, vertices, halo, ink, dash))
        if tile is selected_tile:
            overlays.append((tile, vertices, "#fff9e6", "#202e31", ()))

    for tile, first, second, color, territory in edges:
        item = canvas.create_line(
            *first,
            *second,
            fill=color,
            width=max(1, min(4, radius * (0.21 if territory else 0.11))),
            capstyle="round",
            tags=("territory-border" if territory else "coast",),
        )
        tile_items[item] = tile
    for tile, x, y, dx, dy in piers:
        # Draw after the sea hex so that it cannot hide the end of the pier.
        a, b = x + 0.67 * dx, y + 0.67 * dy
        for line in (
            (x + 0.31 * dx, y + 0.31 * dy, a, b),
            (a - 0.1 * dy, b + 0.1 * dx, a + 0.1 * dy, b - 0.1 * dx),
        ):
            item = canvas.create_line(
                *line, width=max(2, radius * 0.12), fill="#714d36", tags="pier"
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

    return tile_items


def border_colors(colors: dict[str, str]) -> dict[str, str]:
    """Use the same darkened faction colors for borders and pending claims."""
    return {owner: blend(color, "#192927", 0.33) for owner, color in colors.items()}


def draw_claim(
    canvas: tk.Canvas, tile: Tile, layout: tuple[float, float, float], color: str
) -> list[int]:
    """Draw the diagonal stripes of a pending conquest."""
    radius, left, top = layout
    x, y = left + tile.x * radius, top + tile.y * radius
    items = []
    for band in CONQUEST_BANDS:
        if band:
            stripe = [(x + dx * radius, y + dy * radius) for dx, dy in band]
            items.append(
                canvas.create_polygon(stripe, fill=color, tags="pending-conquest")
            )
    return items


def draw_markers(
    canvas: tk.Canvas,
    world: WorldState,
    layout: tuple[float, float, float],
    display: Display,
    units: tuple[MapUnit, ...],
    *,
    selected_tile: Optional[Tile] = None,
    idle_tiles: frozenset[int] = frozenset(),
) -> dict[int, Tile]:
    """Draw cities and units with labels positioned for the current viewport."""
    tile_items = {}
    width, height = canvas.winfo_width(), canvas.winfo_height()
    radius, left, top = layout
    tiles, players = world.tiles, world.players
    mode = display.mode
    unit_colors = display.colors(players)
    player_numbers = {
        player.player_id: number for number, player in enumerate(players, 1)
    }
    for i, province in enumerate(world.provinces):
        if (
            not province
            or province.capital_of
            or not (province.former_city_name or tiles[i].structure)
        ):
            continue
        tile = tiles[i]
        x, y = left + tile.x * radius, top + tile.y * radius
        if not (-radius <= x <= width + radius and -radius <= y <= height + radius):
            continue
        d = max(3, radius * 0.32)
        tile_items[
            canvas.create_oval(
                x - d,
                y - d,
                x + d,
                y + d,
                outline="#554535",
                width=2,
                dash=(2, 2),
                tags="former-capital",
            )
        ] = tile
        if display.names and radius >= 13 and province.former_city_name:
            for item in draw_name_label(
                canvas,
                x,
                y,
                d,
                province.former_city_name,
                unit_colors.get(province.owner_id, NEUTRAL_CAPITAL),
                ("former-capital",),
            ):
                tile_items[item] = tile
    for player in players:
        tile = world.capital_tile(player)
        if tile is None:
            continue
        x, y = left + tile.x * radius, top + tile.y * radius
        if -radius <= x <= width + radius and -radius <= y <= height + radius:
            owner = world.province_at(tile).owner_id
            color = unit_colors.get(owner, NEUTRAL_CAPITAL)
            name = player.capital_name
            if owner in player_numbers:
                name = f"{player_numbers[owner]} · {name}"
            for item in draw_capital_marker(
                canvas, x, y, radius, name if display.names else "", color
            ):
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
                blend(
                    unit_colors[unit.controller],
                    "#384c52",
                    (1 - unit.health / unit.spec.max_health) * 0.65
                    if mode == "Military"
                    else 0.42
                    if not unit.can_move(world.round_number)
                    else 0,
                ),
                veteran=unit.experience > 0,
                show_sandbags=unit.spec.can_entrench and unit.defence > 0,
                show_health=display.health,
                player_number=player_numbers[unit.controller],
                name=unit.name,
                idle=unit.tile_index in idle_tiles,
                selected=tile is selected_tile,
                health=unit.health / unit.spec.max_health,
            ):
                tile_items[item] = tile
    # Keep every unit selectable even where nearby name labels overlap.
    canvas.tag_raise("unit-square")
    return tile_items
