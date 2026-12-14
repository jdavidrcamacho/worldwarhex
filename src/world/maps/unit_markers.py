"""Clickable square markers with white unit symbols."""

import tkinter as tk

from .unit_types import UNIT_TYPES


def draw_unit_marker(
    canvas: tk.Canvas,
    kind: str,
    x: float,
    y: float,
    size: float,
    color: str,
    *,
    selected: bool = False,
) -> list[int]:
    """Draw the unit at a canvas pixel position and return its tagged item IDs.

    Size is the marker's half-width. A selected marker gets a white outline.
    """
    white = "#ffffff"
    tags = ("map-unit",)
    items = [
        canvas.create_rectangle(
            x - size,
            y - size,
            x + size,
            y + size,
            fill=color,
            outline=white if selected else "#172429",
            width=2 if selected else 1,
            tags=tags,
        )
    ]
    symbol = UNIT_TYPES[kind].symbol
    width = max(1, size * 0.13)
    if symbol == "X":
        d = size * 0.65
        for direction in (-1, 1):
            items.append(
                canvas.create_line(
                    x - d,
                    y - direction * d,
                    x + d,
                    y + direction * d,
                    fill=white,
                    width=width,
                    tags=tags,
                )
            )
    elif symbol in ("●", "⬭"):
        dx, dy = (0.32, 0.32) if symbol == "●" else (0.70, 0.39)
        items.append(
            canvas.create_oval(
                x - dx * size,
                y - dy * size,
                x + dx * size,
                y + dy * size,
                fill=white if symbol == "●" else "",
                outline=white,
                width=width,
                tags=tags,
            )
        )
    else:
        items.append(
            canvas.create_text(
                x,
                y,
                text=symbol,
                fill=white,
                font=(
                    "TkDefaultFont",
                    -max(4, round(size * (0.95 if symbol == "DD" else 1.4))),
                    "bold",
                ),
                tags=tags,
            )
        )
    return items
