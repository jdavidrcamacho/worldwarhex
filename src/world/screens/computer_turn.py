"""Play resolved computer orders on a temporary map without advancing the simulation."""

import tkinter as tk
from collections import deque
from dataclasses import dataclass
from typing import Callable, Optional

from ..maps.canvas import draw_map
from ..maps.combat import CombatExchange
from ..maps.combat_overlay import CombatFlash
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

    def __init__(self, speed: int = 1):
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
        # A computer may have claimed land before another human took their turn.
        computers = {p.player_id for p in before.players if p.controller == "computer"}
        if captures and (
            self.steps
            or any(after.provinces[i].owner_id in computers for i in captures)
        ):
            self.steps.append(Step(after, None, captures=captures))

    def play(
        self, area: tk.Frame, announce: Callable[[Step], None], done: Callable[[], None]
    ) -> None:
        self.announce = announce
        self.done = done
        self.canvas = tk.Canvas(area, bg=BACKGROUND, highlightthickness=0)
        self.canvas.place(relwidth=1, relheight=1)
        self.canvas.focus_set()
        self.canvas.bind("<Destroy>", self._cancel)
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
        items = draw_map(
            canvas,
            world,
            None,
            view,
            world.units,
            pending_conquests=world.pending_conquests,
        )
        radius, left, top = view.layout(width, height)
        delay = 450
        if step.exchange:
            self.flash.show(world.tiles[source], world.tiles[target], step.exchange)
            self.flash.draw()
            delay = 700
        elif step.captures or (source is not None and source == target):
            for i in step.captures or (target,):
                tile = world.tiles[i]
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
            delay = 750 if step.captures else 500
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
