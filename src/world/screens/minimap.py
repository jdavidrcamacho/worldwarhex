"""Small clickable terrain overview for navigating zoomed maps."""

import tkinter as tk
from typing import Callable

from ..maps.canvas import LAND, NEUTRAL_CAPITAL, SEA
from ..maps.model import WorldState
from ..maps.viewport import MapViewport


class Minimap:
    """Show all unit positions and the viewport over cached terrain."""

    def __init__(
        self,
        parent: tk.Canvas,
        world: WorldState,
        viewport: MapViewport,
        redraw: Callable[[], None],
    ):
        self.viewport = viewport
        self.parent = parent
        self.redraw = redraw
        self.enabled = len(world.tiles) > 1000
        self.scale = 154 / viewport.map_width
        self.height = round(self.scale * viewport.map_height)
        self.canvas = tk.Canvas(
            parent,
            width=154,
            height=self.height,
            bg=SEA,
            highlightthickness=1,
            highlightbackground="#fffdf3",
        )
        for tile in world.tiles:
            if tile.terrain == "Land":
                x, y = tile.x * self.scale, tile.y * self.scale
                d = 2 * self.scale
                self.canvas.create_rectangle(x, y, x + d, y + d, fill=LAND, outline="")

        def jump(event):
            viewport.zoom = max(2, viewport.zoom)
            viewport.offset_x = viewport.map_width / 2 - event.x / self.scale
            viewport.offset_y = viewport.map_height / 2 - event.y / self.scale
            parent.focus_set()
            redraw()

        self.canvas.bind("<Button-1>", jump)

    def toggle(self):
        self.enabled = not self.enabled
        self.redraw()

    def refresh(self, world: WorldState):
        width, height = self.parent.winfo_width(), self.parent.winfo_height()
        radius = self.viewport.radius(width, height)
        if not self.enabled or radius <= 0:
            self.canvas.place_forget()
            return
        self.canvas.place(x=8, y=8)
        self.canvas.delete("view", "unit", "capital")
        for player in world.players:
            owner = world.owner(player.start)
            x, y = (
                (player.start.x + 1) * self.scale,
                (player.start.y + 0.87) * self.scale,
            )
            self.canvas.create_oval(
                x - 3,
                y - 3,
                x + 3,
                y + 3,
                fill=owner.color if owner else NEUTRAL_CAPITAL,
                outline="white",
                tags="capital",
            )

        colors = {p.player_id: p.color for p in world.players}
        for unit in world.units:
            tile = world.tiles[unit.tile_index]
            x, y = (tile.x + 1) * self.scale, (tile.y + 0.87) * self.scale
            self.canvas.create_rectangle(
                x - 2,
                y - 2,
                x + 2,
                y + 2,
                fill=colors[unit.controller],
                outline="#172429",
                tags="unit",
            )

        x = self.scale * (self.viewport.map_width / 2 - self.viewport.offset_x)
        y = self.scale * (self.viewport.map_height / 2 - self.viewport.offset_y)
        dx, dy = self.scale * width / (2 * radius), self.scale * height / (2 * radius)
        self.canvas.create_rectangle(
            max(2, x - dx),
            max(2, y - dy),
            min(153, x + dx),
            min(self.height - 1, y + dy),
            outline="white",
            width=2,
            tags="view",
        )
