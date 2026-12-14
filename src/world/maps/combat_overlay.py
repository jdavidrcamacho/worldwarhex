"""Short-lived shot and damage overlays for the map canvas."""

import tkinter as tk
from typing import Optional

from .combat import CombatExchange
from .hexes import Tile
from .viewport import MapViewport

TAG = "combat-flash"


class CombatFlash:
    """Track and render the latest exchange for a single map canvas."""

    def __init__(self, canvas: tk.Canvas, viewport: MapViewport) -> None:
        """Attach the overlay and release its timer when the canvas closes."""
        self.canvas = canvas
        self.viewport = viewport
        self._flash: Optional[tuple[Tile, Tile, CombatExchange]] = None
        self._timer: Optional[str] = None
        canvas.bind("<Destroy>", self._cancel_timer, add="+")

    def _cancel_timer(self, _event=None) -> None:
        """Cancel the pending expiry callback if one is active."""
        if self._timer is not None:
            self.canvas.after_cancel(self._timer)
            self._timer = None

    def clear(self) -> None:
        """Remove the combat overlay and cancel its pending expiry callback."""
        self._cancel_timer()
        self._flash = None
        self.canvas.delete(TAG)

    def show(self, attacker: Tile, defender: Tile, exchange: CombatExchange) -> None:
        """Keep the latest exchange available to redraw until the timer expires."""
        self.clear()
        self._flash = attacker, defender, exchange
        self._timer = self.canvas.after(800, self.clear)

    def draw(self) -> None:
        """Paint the active exchange at map coordinates after the map redraw."""
        if self._flash is None:
            return
        attacker, defender, exchange = self._flash
        canvas, viewport = self.canvas, self.viewport
        radius, left, top = viewport.layout(canvas.winfo_width(), canvas.winfo_height())
        if radius <= 0:
            return
        points = [
            (left + tile.x * radius, top + tile.y * radius)
            for tile in (attacker, defender)
        ]
        start, end = points
        canvas.create_line(
            *start,
            *end,
            fill="#392f30",
            width=4,
            tags=(TAG,),
            state="disabled",
        )
        canvas.create_line(
            *start,
            *end,
            fill="#ffd47f",
            width=2,
            arrow="last",
            tags=(TAG,),
            state="disabled",
        )
        for (x, y), damage in zip(
            points, (exchange.attacker_damage, exchange.defender_damage)
        ):
            if not damage:
                continue
            y -= max(12, radius * 0.6)
            amount = canvas.create_text(
                x,
                y,
                text=f"−{damage}",
                fill="#fff3d4",
                font=("TkDefaultFont", -13, "bold"),
                tags=(TAG,),
                state="disabled",
            )
            box = canvas.bbox(amount)
            if box:
                x1, y1, x2, y2 = box
                background = canvas.create_rectangle(
                    x1 - 2,
                    y1,
                    x2 + 2,
                    y2,
                    fill="#773940",
                    outline="",
                    tags=(TAG,),
                    state="disabled",
                )
                canvas.tag_lower(background, amount)
