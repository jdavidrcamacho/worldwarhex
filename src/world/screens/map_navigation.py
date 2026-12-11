"""Mouse and keyboard-focusable controls for the map viewport."""

import tkinter as tk
from typing import Callable

from ..maps.viewport import ZOOM_STEP, MapViewport
from .theme import action_button


def bind_map_navigation(
    canvas: tk.Canvas,
    controls: tk.Frame,
    viewport: MapViewport,
    redraw: Callable[[], None],
) -> None:
    """Bind wheel zoom, drag-to-pan, and the map toolbar."""
    last_x = last_y = 0

    def zoom(factor: float, point=None) -> None:
        width, height = canvas.winfo_width(), canvas.winfo_height()
        x, y = point if point is not None else (width / 2, height / 2)
        viewport.zoom_at(x, y, width, height, factor)
        redraw()

    def scroll(event: tk.Event) -> str:
        if event.num == 4 or event.delta > 0:
            zoom(ZOOM_STEP, (event.x, event.y))
        elif event.num == 5 or event.delta < 0:
            zoom(1 / ZOOM_STEP, (event.x, event.y))
        return "break"

    def start_pan(event: tk.Event) -> str:
        nonlocal last_x, last_y
        last_x, last_y = event.x, event.y
        canvas.configure(cursor="fleur")
        return "break"

    def drag(event: tk.Event) -> str:
        nonlocal last_x, last_y
        viewport.pan(
            event.x - last_x,
            event.y - last_y,
            canvas.winfo_width(),
            canvas.winfo_height(),
        )
        last_x, last_y = event.x, event.y
        redraw()
        return "break"

    def finish_pan(_event: tk.Event) -> str:
        canvas.configure(cursor="")
        return "break"

    def reset() -> None:
        viewport.reset()
        redraw()

    for event in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
        canvas.bind(event, scroll)
    for button in (2, 3):
        canvas.bind(f"<ButtonPress-{button}>", start_pan)
        canvas.bind(f"<B{button}-Motion>", drag)
        canvas.bind(f"<ButtonRelease-{button}>", finish_pan)

    action_button(
        controls, text="−", width=3, command=lambda: zoom(1 / ZOOM_STEP)
    ).pack(side="left", padx=(0, 4))
    action_button(controls, text="+", width=3, command=lambda: zoom(ZOOM_STEP)).pack(
        side="left", padx=(0, 4)
    )
    action_button(controls, text="Fit map", command=reset).pack(side="left")
