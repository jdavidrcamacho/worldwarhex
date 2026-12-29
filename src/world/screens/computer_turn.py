"""Play resolved computer orders on a temporary map without advancing the simulation."""

import tkinter as tk
from collections import deque
from dataclasses import dataclass, replace
from typing import Callable, Optional

from ..maps.canvas import border_colors, draw_claim, draw_markers, draw_terrain
from ..maps.combat import CombatExchange
from ..maps.combat_overlay import CombatFlash
from ..maps.display import Display
from ..maps.hexes import CORNERS
from ..maps.model import Player, WorldState
from ..maps.viewport import MapViewport
from .theme import BACKGROUND


@dataclass(frozen=True)
class Step:
    world: WorldState
    player: Optional[Player]
    source: Optional[int] = None
    target: Optional[int] = None
    exchange: Optional[CombatExchange] = None
    captures: tuple[int, ...] = ()
    repairs: tuple[tuple[int, int], ...] = ()


def movement_path(world: WorldState, source: int, target: int) -> list[int]:
    """Recover a shortest legal route from the post-move snapshot."""
    if target in world.graph.neighbors[source]:
        return [source, target]
    blocked = {u.tile_index for u in world.units}
    blocked.discard(target)
    terrain = world.tiles[source].terrain
    paths = deque([[source]])
    seen = {source}
    while paths:
        path = paths.popleft()
        for index in world.graph.neighbors[path[-1]]:
            if index == target:
                return [*path, index]
            tile = world.tiles[index]
            if (
                index not in seen
                and index not in blocked
                and tile.terrain == terrain
                and not tile.feature
            ):
                seen.add(index)
                paths.append([*path, index])
    return []


class ComputerTurn:
    """Replay every computer order for players and spectators alike."""

    def __init__(self, speed: int = 1, display=None):
        self.display = display
        self.speed = speed
        self.steps: deque[Step] = deque()
        self.timer = None

    def action(
        self,
        world: WorldState,
        key: str,
        source: Optional[int],
        target: Optional[int],
        exchange: Optional[CombatExchange],
    ) -> None:
        player = next(p for p in world.players if p.player_id == key)
        self.steps.append(Step(world, player, source, target, exchange))

    def resolution(self, before: WorldState, after: WorldState) -> None:
        """Show ownership changes together, as resolved by the round rules."""
        captures = tuple(
            i
            for i, owner in before.pending_conquests
            if after.provinces[i].owner_id == owner
        )
        prior = {u.tile_index: u.health for u in before.units}
        repairs = tuple(
            (u.tile_index, u.health - prior[u.tile_index])
            for u in after.units
            if u.health > prior.get(u.tile_index, u.health)
        )
        if captures or repairs:
            self.steps.append(Step(after, None, captures=captures, repairs=repairs))

    def _resolve(self, step, radius, left, top, frame=0):
        """Fade new borders in and float actual repairs above surviving units."""
        canvas = self.canvas
        canvas.delete("resolution")
        world = step.world
        for index in step.captures:
            tile = world.tiles[index]
            player = world.owner(tile)
            color = (
                self.display.colors(world.players)[player.player_id]
                if self.display and player
                else "#ffdc64"
            )
            canvas.create_polygon(
                [
                    (left + (tile.x + x) * radius, top + (tile.y + y) * radius)
                    for x, y in CORNERS
                ],
                fill=color,
                stipple=("gray12", "gray25", "gray50", "gray25")[frame // 3],
                outline="#ffdc64",
                width=2,
                tags="resolution",
            )
        for index, amount in step.repairs:
            tile = world.tiles[index]
            canvas.create_text(
                left + tile.x * radius,
                top + tile.y * radius - radius - frame,
                text=f"+{amount}",
                font=("TkDefaultFont", 11, "bold"),
                fill="#075634",
                tags="resolution",
            )
        if frame < 11:
            self.timer = canvas.after(
                60 // self.speed, self._resolve, step, radius, left, top, frame + 1
            )
        else:
            self.timer = canvas.after(60 // self.speed, self._next)

    def play(
        self, area: tk.Frame, announce: Callable[[Step], None], done: Callable[[], None]
    ) -> None:
        self.announce = announce
        self.done = done
        self.canvas = tk.Canvas(area, bg=BACKGROUND, highlightthickness=0)
        self.canvas.place(relwidth=1, relheight=1)
        self.canvas.focus_set()
        self.canvas.bind("<Destroy>", self._cancel)
        self._terrain_key = None
        self.viewport = MapViewport(self.steps[0].world.tiles)
        self.flash = CombatFlash(self.canvas, self.viewport)
        self.timer = self.canvas.after(20, self._next)

    def _cancel(self, _event=None):
        if self.timer is not None:
            self.canvas.after_cancel(self.timer)
            self.timer = None

    def finish(self):
        self._cancel()
        self.steps.clear()
        self.canvas.destroy()
        self.done()

    def _draw_step(self, world, layout):
        """Pan the existing landscape between orders at the same scale."""
        canvas = self.canvas
        radius, left, top = layout
        display = replace(self.display, mode="Standard") if self.display else Display()
        key = (
            radius,
            world.provinces,
            world.players,
            display.grid,
            display.tint,
            display.accessible,
        )
        if key != self._terrain_key:
            draw_terrain(
                canvas, world, layout, display, world.pending_conquests, full_map=True
            )
            self._terrain_key = key
        else:
            canvas.delete(
                "map-unit", "map-capital", "former-capital", "capture", "resolution"
            )
            dx, dy = left - self._left, top - self._top
            if dx or dy:
                canvas.move("all", dx, dy)
            if self._claims != world.pending_conquests and radius > 0:
                canvas.delete("pending-conquest")
                if world.pending_conquests:
                    colors = border_colors(display.colors(world.players))
                    for index, controller in world.pending_conquests:
                        draw_claim(
                            canvas, world.tiles[index], layout, colors[controller]
                        )
                    canvas.tag_raise("pending-conquest", "terrain || feature || detail")
        self._claims = world.pending_conquests
        self._left, self._top = left, top
        return (
            draw_markers(canvas, world, layout, display, world.units)
            if radius > 0
            else {}
        )

    def _next(self):
        self.timer = None
        if not self.steps:
            self.finish()
            return
        step = self.steps.popleft()
        self.announce(step)
        world, source, target = step.world, step.source, step.target
        canvas, view = self.canvas, self.viewport
        width, height = canvas.winfo_width(), canvas.winfo_height()
        view.reset()
        if target is not None and view.radius(width, height) > 0:
            view.zoom = max(1, min(3, 10 / view.radius(width, height)))
            view.center_on(world.tiles[target])
        self.flash.clear()
        layout = view.layout(width, height)
        radius, left, top = layout
        items = self._draw_step(world, layout)
        delay = 450
        if step.exchange:
            shooter = world.unit_at(world.tiles[source])
            self.flash.show(
                world.tiles[source],
                world.tiles[target],
                step.exchange,
                self.speed,
                shooter.kind if shooter else "",
                world.unit_at(world.tiles[target]) is None,
            )
            self.flash.draw()
            delay = 700
        elif step.captures or step.repairs:
            self._resolve(step, radius, left, top)
            return
        elif source is not None and source == target:
            tile = world.tiles[target]
            canvas.create_polygon(
                [
                    (left + (tile.x + x) * radius, top + (tile.y + y) * radius)
                    for x, y in CORNERS
                ],
                fill="",
                outline="#ffdc64",
                width=3,
                tags="capture",
            )
            delay = 500
        elif source is not None:
            path = movement_path(world, source, target)
            if path:
                for item, tile in items.items():
                    if tile is world.tiles[target] and "map-unit" in canvas.gettags(
                        item
                    ):
                        canvas.addtag_withtag("moving", item)
                canvas.tag_raise("moving")
                points = [
                    (world.tiles[i].x * radius, world.tiles[i].y * radius) for i in path
                ]
                self._move(points)
                return
        self.timer = canvas.after(delay // self.speed, self._next)

    def _move(self, points: list[tuple[float, float]]) -> None:
        """Slide the marker along the route, updating only the moving canvas items."""
        x, y = points[0]
        self.canvas.move("moving", x - points[-1][0], y - points[-1][1])
        frames = 16

        def tick(frame: int):
            nonlocal x, y
            segment = (frame - 1) // frames
            fraction = (frame - segment * frames) / frames
            start, end = points[segment : segment + 2]
            nx, ny = (a + (b - a) * fraction for a, b in zip(start, end))
            self.canvas.move("moving", nx - x, ny - y)
            x, y = nx, ny
            if frame == frames * (len(points) - 1):
                self.timer = self.canvas.after(150 // self.speed, self._next)
            else:
                self.timer = self.canvas.after(round(19 / self.speed), tick, frame + 1)

        self.timer = self.canvas.after(round(19 / self.speed), tick, 1)
