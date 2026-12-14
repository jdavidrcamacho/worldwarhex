"""Drag-to-resize divider for the right-side hex panel."""

import tkinter as tk
from typing import Callable

from .theme import ACCENT

DEFAULT_PANEL_WIDTH = 350
MIN_PANEL_WIDTH = 330
MIN_MAP_WIDTH = 250
DIVIDER_WIDTH = 6
DIVIDER_COLOR = "#bbd7d4"


def build_panel_divider(
    area: tk.Frame, canvas: tk.Canvas, panel: tk.Frame
) -> tuple[Callable[[], None], Callable[[], None]]:
    """Return callbacks that show and hide the panel and its resize handle."""
    divider = tk.Frame(
        area, width=DIVIDER_WIDTH, bg=DIVIDER_COLOR, cursor="sb_h_double_arrow"
    )
    preferred_width = DEFAULT_PANEL_WIDTH
    drag_x = 0
    drag_width = DEFAULT_PANEL_WIDTH

    def bounded_width(width: int) -> int:
        """Clamp the requested panel width with the map's minimum width in mind."""
        maximum = max(
            MIN_PANEL_WIDTH, area.winfo_width() - MIN_MAP_WIDTH - DIVIDER_WIDTH
        )
        return min(max(width, MIN_PANEL_WIDTH), maximum)

    def fit_panel(_event=None) -> None:
        """Apply the preferred width within the available space."""
        panel.configure(width=bounded_width(preferred_width))

    def start_drag(event: tk.Event) -> None:
        """Record the pointer and panel width at the start of resizing."""
        nonlocal drag_x, drag_width
        drag_x, drag_width = event.x_root, panel.winfo_width()

    def drag(event: tk.Event) -> None:
        """Resize the panel from the horizontal drag distance."""
        nonlocal preferred_width
        preferred_width = bounded_width(drag_width + drag_x - event.x_root)
        fit_panel()

    def show() -> None:
        """Pack the details panel and divider beside the map."""
        fit_panel()
        panel.pack(side="right", fill="y", before=canvas)
        divider.pack(side="right", fill="y", before=canvas)

    def hide() -> None:
        """Remove the details panel and divider from the layout."""
        divider.pack_forget()
        panel.pack_forget()

    area.bind("<Configure>", fit_panel, add="+")
    divider.bind("<ButtonPress-1>", start_drag)
    divider.bind("<B1-Motion>", drag)
    divider.bind("<Enter>", lambda _event: divider.configure(bg=ACCENT))
    divider.bind("<Leave>", lambda _event: divider.configure(bg=DIVIDER_COLOR))
    return show, hide
