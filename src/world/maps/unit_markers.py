"""Clickable unit and capital markers with faction colors."""

import tkinter as tk

from .unit_types import UNIT_TYPES


def marker_ink(color: str) -> str:
    """Choose a light or dark symbol for the player's marker color."""
    channels = [int(color[index : index + 2], 16) / 255 for index in (1, 3, 5)]
    linear = [
        channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4
        for channel in channels
    ]
    luminance = sum(
        value * weight for value, weight in zip(linear, (0.2126, 0.7152, 0.0722))
    )
    # Choose the larger relative luminance contrast for rank and unit labels.
    return "#000000" if (luminance + 0.05) ** 2 > 1.05 * 0.05 else "#ffffff"


def draw_unit_marker(
    canvas: tk.Canvas,
    kind: str,
    x: float,
    y: float,
    size: float,
    color: str,
    *,
    player_number: int,
    name: str = "",
    selected: bool = False,
    idle: bool = False,
    health: float = 1,
    show_health: bool = True,
    veteran: bool = False,
    show_sandbags: bool = False,
) -> list[int]:
    """Draw the unit at a canvas pixel position and return its tagged item IDs.

    Size is the marker's half-width. A selected marker gets a white outline.
    """
    ink = marker_ink(color)
    tags = ("map-unit", "unit-square")
    items = [
        canvas.create_rectangle(
            x - size + 2,
            y - size + 2,
            x + size + 2,
            y + size + 2,
            fill="#344643",
            outline="",
            tags=tags,
        ),
        canvas.create_rectangle(
            x - size,
            y - size,
            x + size,
            y + size,
            fill=color,
            outline="#fff0ba" if selected else "#172429",
            width=2 if selected else 1,
            tags=tags,
        ),
    ]
    symbol = UNIT_TYPES[kind].symbol
    width = max(1.3, size * 0.19)
    if symbol == "X":
        d = size * 0.65
        for direction in (-1, 1):
            items.append(
                canvas.create_line(
                    x - d,
                    y - direction * d,
                    x + d,
                    y + direction * d,
                    fill=ink,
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
                fill=ink if symbol == "●" else "",
                outline=ink,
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
                fill=ink,
                font=(
                    "TkDefaultFont",
                    -max(4, round(size * (0.95 if symbol == "DD" else 1.4))),
                    "bold",
                ),
                tags=tags,
            )
        )
    if idle:
        dx, dy = x - size, y - size
        dot = min(4, size * 0.45)
        items.append(
            canvas.create_oval(
                dx - dot,
                dy - dot,
                dx + dot,
                dy + dot,
                fill="#7fffab",
                outline="#123934",
                tags=(*tags, "idle-unit"),
            )
        )
    if size >= 6.5:
        badge_x, badge_y = x + size * 0.82, y - size * 0.82
        items.extend(
            (
                canvas.create_oval(
                    badge_x - 5,
                    badge_y - 5,
                    badge_x + 5,
                    badge_y + 5,
                    fill="#fffdf3",
                    outline="#172429",
                    tags=tags,
                ),
                canvas.create_text(
                    badge_x,
                    badge_y,
                    text=str(player_number),
                    fill="#172429",
                    font=("TkDefaultFont", -8, "bold"),
                    tags=tags,
                ),
            )
        )
    if veteran and size >= 6:
        items.append(
            canvas.create_line(
                x - 3,
                y - size + 3,
                x,
                y - size,
                x + 3,
                y - size + 3,
                fill="#ffe399",
                width=2,
                tags=tags,
            )
        )
    if show_sandbags:
        items.append(
            canvas.create_line(
                x - size,
                y + size * 0.6,
                x - size * 0.6,
                y + size,
                x + size * 0.6,
                y + size,
                x + size,
                y + size * 0.6,
                fill="#ffe1a3",
                width=3,
                dash=(4, 1),
                tags=(*tags, "sandbags"),
            )
        )
    if show_health and (selected or health < 1):
        bar_left, bar_right = x - size, x + size
        top = y + size + 2
        items.append(
            canvas.create_rectangle(
                bar_left,
                top,
                bar_right,
                top + 4,
                fill="#352b31",
                outline="#172429",
                tags=tags,
            )
        )
        items.append(
            canvas.create_rectangle(
                bar_left + 1,
                top + 1,
                bar_left + 1 + (bar_right - bar_left - 2) * health,
                top + 3,
                fill="#6cdb9f" if health >= 0.4 else "#ff986f",
                outline="",
                tags=tags,
            )
        )
    if name:
        items.extend(
            draw_name_label(
                canvas, x, y, size + 2, name, color, ("map-unit", "unit-name")
            )
        )
    return items


def draw_capital_marker(
    canvas: tk.Canvas, x: float, y: float, radius: float, name: str, color: str
) -> list[int]:
    """Draw a city badge, with a readable name once there is room on the map."""
    size = max(4, min(13, radius * 0.63))
    tags = ("map-capital",)
    items = [
        canvas.create_polygon(
            x,
            y - size,
            x + size,
            y,
            x,
            y + size,
            x - size,
            y,
            fill="#23363a",
            outline="#fff0c8",
            width=1,
            tags=tags,
        ),
        canvas.create_line(
            x - size * 0.45,
            y + size * 0.24,
            x - size * 0.45,
            y - size * 0.26,
            x,
            y - size * 0.26,
            x,
            y - size * 0.5,
            x + size * 0.45,
            y - size * 0.5,
            x + size * 0.45,
            y + size * 0.24,
            fill="#fff0c8",
            width=max(1, size * 0.15),
            tags=tags,
        ),
        canvas.create_line(
            x - size * 0.45,
            y + size * 0.3,
            x + size * 0.45,
            y + size * 0.3,
            fill=color,
            width=max(1, size * 0.21),
            tags=tags,
        ),
    ]
    if name and radius >= 13:
        items.extend(draw_name_label(canvas, x, y, size, name, color, tags))
    return items


def draw_name_label(
    canvas: tk.Canvas,
    x: float,
    y: float,
    size: float,
    name: str,
    color: str,
    tags: tuple[str, ...],
) -> list[int]:
    """Keep the clickable label inside the canvas and clear of the marker."""
    items = []
    text = canvas.create_text(
        x,
        y - size - 5,
        text=name,
        fill="#fff6de",
        anchor="s",
        font=("TkDefaultFont", -11, "bold"),
        width=122,
        justify="center",
        tags=tags,
    )
    box = canvas.bbox(text)
    if box:
        left, top, right, bottom = box
        dx = max(0, 5 - left) - max(0, right - canvas.winfo_width() + 5)
        dy = max(0, 5 - top)
        if top < 3 and "unit-name" in tags:
            dy = y + size + 7 - top
        canvas.move(text, dx, dy)
        label = canvas.create_rectangle(
            left + dx - 3,
            top + dy - 1,
            right + dx + 3,
            bottom + dy + 1,
            fill="#23363a",
            outline=color,
            tags=tags,
        )
        canvas.tag_lower(label, text)
        items.append(label)
    items.append(text)
    return items
