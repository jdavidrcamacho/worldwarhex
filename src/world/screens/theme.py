"""Shared colors and Tkinter styling for World."""

import tkinter as tk
from typing import Optional

from ..maps.hexes import CORNERS

BACKGROUND = "#e8f4f3"
PANEL = "#f8fcfb"
INK = "#203d45"
MUTED = "#48656d"
ACCENT = "#176d68"


def action_button(parent: tk.Misc, *, primary: bool = False, **options) -> tk.Button:
    """Create a button with shared active, disabled, and keyboard focus colors."""
    return tk.Button(
        parent,
        bg=ACCENT if primary else "#dcefed",
        fg="#ffffff" if primary else INK,
        activebackground="#125752" if primary else "#c4e3df",
        activeforeground="#ffffff" if primary else INK,
        disabledforeground="#52686c",
        highlightbackground=PANEL,
        highlightcolor=ACCENT,
        highlightthickness=1,
        relief="flat",
        pady=4,
        **options,
    )


def menu_card(
    parent: tk.Misc, title: str, *, artwork: Optional[tk.PhotoImage] = None
) -> tk.Frame:
    """Create the menu surface with a small hex-map illustration."""
    card = tk.Frame(
        parent,
        bg=PANEL,
        padx=24,
        pady=20,
        highlightthickness=1,
        highlightbackground="#bdddd9",
    )
    if artwork is not None:
        image_label = tk.Label(card, image=artwork, bg=PANEL, borderwidth=0)
        image_label.image = artwork
        image_label.pack(pady=(0, 14))
    else:
        art = tk.Canvas(card, width=320, height=76, bg="#caeae5", highlightthickness=0)
        art.pack(fill="x", pady=(0, 14))
        for column in range(10):
            for row in range(3):
                x = 25 + 30 * column
                y = 5 + 35 * row + 17 * (column % 2)
                land = (column - 4) ** 2 + (row - 1) ** 2 * 4 <= 9
                color = "#f3d9a0" if land else "#8dccca"
                if (column, row) in ((3, 1), (6, 1)):
                    color = "#e67d61"
                points = [
                    coordinate
                    for dx, dy in CORNERS
                    for coordinate in (x + dx * 19, y + dy * 19)
                ]
                art.create_polygon(points, fill=color, outline="#add7cf")
    tk.Label(
        card, text=title, bg=PANEL, fg=INK, font=("TkDefaultFont", 26, "bold")
    ).pack(pady=(0, 14))
    return card
