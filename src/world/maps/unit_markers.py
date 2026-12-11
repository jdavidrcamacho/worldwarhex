"""Small square unit markers with scalable map symbols."""

import tkinter as tk

SYMBOLS = {
    "division": (
        (
            (-0.62, -0.16),
            (-0.46, -0.16),
            (-0.36, -0.56),
            (0.32, -0.56),
            (0.46, -0.16),
            (0.63, -0.16),
            (0.63, 0.04),
            (-0.62, 0.04),
        ),
        ((-0.34, 0.18), (0.34, 0.18), (0.59, 0.66), (-0.59, 0.66)),
    ),
    "fleet": (
        ((-0.7, 0.12), (0.72, 0.12), (0.41, 0.67), (-0.43, 0.67)),
        ((-0.12, -0.66), (0.52, -0.02), (-0.12, -0.02)),
    ),
}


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
    """Draw the marker and return all of its click targets."""
    items = [
        canvas.create_rectangle(
            x - size,
            y - size,
            x + size,
            y + size,
            fill=color,
            outline="#ffffff" if selected else "#172429",
            width=2 if selected else 1,
            tags=("map-unit",),
        )
    ]
    for symbol in SYMBOLS[kind]:
        points = [(x + dx * size, y + dy * size) for dx, dy in symbol]
        items.append(
            canvas.create_polygon(
                points, fill="#ffffff", outline="", tags=("map-unit",)
            )
        )
    return items
