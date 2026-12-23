"""Drag-to-resize divider for the right-side hex panel."""

import tkinter as tk
from tkinter import ttk
from typing import Callable

from .theme import ACCENT, PANEL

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


def build_panel_body(panel: tk.Frame) -> tk.Frame:
    """Keep the Close button fixed and scroll orders only when they overflow."""
    view = tk.Canvas(panel, bg=PANEL, highlightthickness=0)
    view.pack(fill="both", expand=True)
    scroll = ttk.Scrollbar(panel, orient="vertical", command=view.yview)
    view.configure(yscrollcommand=scroll.set)
    body = tk.Frame(view, bg=PANEL)
    window = view.create_window(0, 0, anchor="nw", window=body)

    def fit(_event: tk.Event) -> None:
        width = view.winfo_width()
        height = body.winfo_reqheight()
        view.itemconfigure(window, width=width)
        view.configure(scrollregion=(0, 0, width, height))
        if height > view.winfo_height():
            scroll.pack(side="right", fill="y", before=view)
        else:
            scroll.pack_forget()

    view.bind("<Configure>", fit)
    body.bind("<Configure>", fit)
    # Tk unmaps a shrinking frame instead of resizing it if the new bottom
    # falls above the current scroll position.
    body.bind("<Unmap>", lambda event: fit(event) if view.winfo_ismapped() else None)
    return body
