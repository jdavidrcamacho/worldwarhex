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

    def show(
        self,
        attacker: Tile,
        defender: Tile,
        exchange: CombatExchange,
        speed=1,
        kind="",
        destroyed=False,
    ) -> None:
        """Keep the latest exchange available to redraw until the timer expires."""
        self.clear()
        self._flash = attacker, defender, exchange
        self.kind = kind
        self.destroyed = destroyed
        self.frame = 0

        def tick():
            self.frame += 1
            if self.frame >= 16:
                self.clear()
                return
            self.canvas.delete(TAG)
            self.draw()
            self._timer = self.canvas.after(42 // speed, tick)

        self._timer = self.canvas.after(42 // speed, tick)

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
        if self.frame < 6:
            t = self.frame / 6
            x = start[0] + (end[0] - start[0]) * t
            y = start[1] + (end[1] - start[1]) * t
            if exchange.indirect or self.kind == "artillery":
                y -= 120 * t * (1 - t)
            d = {"infantry": 2, "tank": 5, "destroyer": 4}.get(self.kind, 3)
            if self.frame < 3:
                a, b = start
                flash = d + 3 - self.frame
                canvas.create_line(
                    a - flash,
                    b,
                    a + flash,
                    b,
                    a,
                    b,
                    a,
                    b - flash,
                    a,
                    b + flash,
                    fill="#fff5c3",
                    width=2,
                    tags=TAG,
                    state="disabled",
                )
            canvas.create_oval(
                x - d,
                y - d,
                x + d,
                y + d,
                fill="#fff2a1",
                outline="#d56923",
                tags=TAG,
                state="disabled",
            )
        else:
            x, y = end
            phase = self.frame - 6
            if self.destroyed and defender.terrain == "Sea":
                canvas.create_oval(
                    x - 5 - phase,
                    y - 3,
                    x + 5 + phase,
                    y + 3,
                    outline="#e4ffff",
                    width=2,
                    tags=TAG,
                    state="disabled",
                )
                canvas.create_polygon(
                    x - 7,
                    y + phase,
                    x + 7,
                    y + phase,
                    x + 4,
                    y + phase + 4,
                    x - 4,
                    y + phase + 4,
                    fill="#273e47",
                    tags=TAG,
                    state="disabled",
                )
            else:
                if defender.structure and exchange.indirect:
                    canvas.create_line(
                        x - 5,
                        y + 5,
                        x - 1,
                        y,
                        x - 3,
                        y - 3,
                        x + 4,
                        y - 8,
                        fill="#352a2a",
                        width=2,
                        tags=TAG,
                        state="disabled",
                    )
                d = (phase + 2) * (1.6 if self.destroyed else 1)
                canvas.create_oval(
                    x - d,
                    y - d - phase,
                    x + d,
                    y + d - phase,
                    fill="#ffb02f" if phase < 4 else "#645956",
                    stipple="gray50",
                    outline="",
                    tags=TAG,
                    state="disabled",
                )
        for (x, y), damage in zip(
            points, (exchange.attacker_damage, exchange.defender_damage)
        ):
            if not damage:
                continue
            y -= max(12, radius * 0.6) + self.frame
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
