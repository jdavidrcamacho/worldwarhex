"""Small clickable terrain overview for navigating zoomed maps."""

import tkinter as tk
from typing import Callable

from ..maps.canvas import LAND, NEUTRAL_CAPITAL, SEA
from ..maps.display import Display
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
        self.display = Display()
        self.political = False
        self.width = 154
        self.land = {}
        self.scale = 154 / viewport.map_width
        self.height = round(self.scale * viewport.map_height)
        self.canvas = tk.Canvas(
            parent,
            width=154,
            height=self.height,
            bg=SEA,
            highlightthickness=2,
            highlightbackground="#183337",
        )
        for i, tile in enumerate(world.tiles):
            if tile.terrain == "Land":
                x, y = tile.x * self.scale, tile.y * self.scale
                d = 2 * self.scale
                self.land[i] = self.canvas.create_rectangle(
                    x, y, x + d, y + d, fill=LAND, outline=""
                )

        def jump(event):
            viewport.zoom = max(2, viewport.zoom)
            viewport.offset_x = viewport.map_width / 2 - event.x / self.scale
            viewport.offset_y = viewport.map_height / 2 - event.y / self.scale
            parent.focus_set()
            redraw()

        self.canvas.bind("<Button-1>", jump)

        self.canvas.bind("<B1-Motion>", jump)
        self.canvas.bind("<Button-3>", self.switch)
        for event in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.canvas.bind(event, self.resize)

    def switch(self, _event):
        self.political = not self.political
        self.redraw()

    def resize(self, event):
        step = 24 if event.num == 4 or event.delta > 0 else -24
        width = max(106, min(self.width + step, 298, self.parent.winfo_width() - 20))
        factor = width / self.width
        self.canvas.scale("all", 0, 0, factor, factor)
        self.width = width
        self.scale *= factor
        self.height = round(self.scale * self.viewport.map_height)
        self.canvas.configure(width=width, height=self.height)
        self.redraw()
        return "break"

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
        colors = self.display.colors(world.players)
        key = (
            self.political,
            tuple(colors.values()),
            tuple(p.owner_id if p else None for p in world.provinces)
            if self.political
            else (),
        )
        if getattr(self, "painted", None) != key:
            for i, item in self.land.items():
                self.canvas.itemconfigure(
                    item,
                    fill=colors.get(world.provinces[i].owner_id, LAND)
                    if self.political
                    else LAND,
                )
            self.painted = key
        for player in world.players:
            tile = world.capital_tile(player)
            if tile is None:
                continue
            owner = world.owner(tile)
            x, y = (
                (tile.x + 1) * self.scale,
                (tile.y + 0.87) * self.scale,
            )
            self.canvas.create_oval(
                x - 3,
                y - 3,
                x + 3,
                y + 3,
                fill=colors[owner.player_id] if owner else NEUTRAL_CAPITAL,
                outline="white",
                tags="capital",
            )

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
            min(self.width - 1, x + dx),
            min(self.height - 1, y + dy),
            outline="white",
            width=2,
            tags="view",
        )
