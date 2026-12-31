"""Session-only round history for comparison charts and territory replay."""

import tkinter as tk
from tkinter import ttk

from ..maps.hexes import CORNERS
from ..maps.unit_markers import marker_ink
from ..maps.viewport import MapViewport
from .theme import action_button

METRICS = (
    "Territory",
    "Deployed",
    "Army HP",
    "Built",
    "Lost",
    "Manpower",
    "Food",
    "Energy",
    "Factories",
    "Built vs lost",
)


def resources(world, player):
    manpower = food = energy = factories = 0
    for t in world.controlled_tiles(player):
        m, f = world.available_production(t)
        r = world.resources_at(t)
        manpower += m
        factories += f
        food += r.food
        energy += r.energy
    return manpower, food, energy, factories


def snapshot(world):
    seats = {p.player_id: i for i, p in enumerate(world.players, 1)}
    ownership = bytes(seats.get(p.owner_id, 0) if p else 0 for p in world.provinces)
    values = []
    for i, (p, s) in enumerate(zip(world.players, world.statistics), 1):
        army = [u for u in world.units if u.controller == p.player_id]
        values.append(
            (
                ownership.count(i),
                len(army),
                sum(u.health for u in army),
                s.units_built,
                s.units_lost,
                *resources(world, p),
            )
        )
    return world.round_number, ownership, values


def add_timeline(book, world, frames, colors):
    page = ttk.Frame(book)
    book.add(page, text="Trends & replay")
    legend = tk.Frame(page, bg="#183337")
    legend.pack(fill="x")
    for i, p in enumerate(world.players, 1):
        tk.Label(
            legend,
            text=f"{i} {p.name[:12]}",
            bg=colors[p.player_id],
            fg=marker_ink(colors[p.player_id]),
            font=("TkDefaultFont", 9, "bold"),
        ).pack(side="left", expand=True)
    controls = ttk.Frame(page)
    controls.pack(fill="x")
    metric = ttk.Combobox(
        controls, state="readonly", values=(*METRICS, "Map replay"), width=14
    )
    metric.current(0)
    metric.pack(side="left")
    label = ttk.Label(controls)
    label.pack(side="right")
    chart = tk.Canvas(page, bg="#183337", height=260, highlightthickness=0)
    chart.pack(fill="both", expand=True)
    palette = list(colors.values())
    view = MapViewport(world.tiles)

    def series(points, color, width, dash=()):
        """Outline dark series against the dark chart without changing team colors."""
        if len(points) < 2:
            return
        if marker_ink(color) == "#ffffff":
            chart.create_line(points, width=width + 2, fill="#e8f4f3", dash=dash)
        chart.create_line(points, width=width, fill=color, dash=dash)

    def draw(_=None):
        w, h = chart.winfo_width(), chart.winfo_height()
        if w < 100 or h < 90:
            return
        chart.delete("all")
        idx = int(slider.get())
        number, owners, values = frames[idx]
        label.configure(text=f"Round {number}")
        k = metric.current()
        if k == len(METRICS):
            for i, p in enumerate(world.players):
                legend.winfo_children()[i].configure(text=f"{i + 1} {p.name[:12]}")
            r, left, t = view.layout(w, h)
            for tile, owner in zip(world.tiles, owners):
                if tile.terrain == "Land":
                    chart.create_polygon(
                        [
                            (left + (tile.x + a) * r, t + (tile.y + b) * r)
                            for a, b in CORNERS
                        ],
                        fill=palette[owner - 1] if owner else "#baaF88",
                        outline="",
                    )
            return
        compare = METRICS[k] == "Built vs lost"
        if compare:
            k = 3
        peak = max(
            1,
            max(
                max(row[3:5]) if compare else row[k]
                for _, _, rows in frames
                for row in rows
            ),
        )

        def x(i):
            return 72 + (w - 145) * i / max(1, len(frames) - 1)

        def y(v):
            return h - 32 - (h - 54) * v / peak

        for v in (0, peak // 2, peak):
            chart.create_line(65, y(v), w - 20, y(v), fill="#436165")
            chart.create_text(60, y(v), text=f"{v:,}", fill="white", anchor="e")
        chart.create_line(x(idx), 10, x(idx), h - 24, fill="#fff2c2", dash=(4, 4))
        chart.create_text(x(idx), h - 13, text=f"R{number}", fill="white")
        for i, color in enumerate(palette):
            points = [(x(j), y(rows[i][k])) for j, (_, _, rows) in enumerate(frames)]
            series(points, color, 3)
            if compare:
                losses = [
                    (x(j), y(rows[i][4])) for j, (_, _, rows) in enumerate(frames)
                ]
                series(losses, color, 2, (5, 4))
                a, b = losses[idx]
                chart.create_rectangle(
                    a - 3, b - 3, a + 3, b + 3, outline=color, width=2
                )
            a, b = points[idx]
            chart.create_oval(a - 4, b - 4, a + 4, b + 4, fill=color, outline="white")
            legend.winfo_children()[i].configure(
                text=f"{i + 1} {world.players[i].name[:8]} · {values[i][k]:,}"
                + (f" / {values[i][4]}" if compare else "")
            )

    timer = None

    def stop(_=None):
        nonlocal timer
        if timer is not None:
            page.after_cancel(timer)
            timer = None
        if _ is None:
            play.configure(text="Play")

    def advance():
        nonlocal timer
        timer = None
        if slider.get() >= len(frames) - 1:
            stop()
            return
        slider.set(slider.get() + 1)
        timer = page.after(550, advance)

    def toggle():
        nonlocal timer
        if timer is not None:
            stop()
        else:
            if slider.get() == len(frames) - 1:
                slider.set(0)
            play.configure(text="Pause")
            timer = page.after(550, advance)

    play = action_button(controls, text="Play", compact=True, command=toggle)
    play.pack(side="left", padx=6)
    if len(frames) == 1:
        play.state(["disabled"])
    slider = tk.Scale(
        controls,
        orient="horizontal",
        from_=0,
        to=len(frames) - 1,
        showvalue=False,
        command=draw,
    )
    slider.pack(side="left", fill="x", expand=True)
    slider.set(len(frames) - 1)
    metric.bind("<<ComboboxSelected>>", draw)
    chart.bind("<Configure>", draw)
    play.bind("<Destroy>", stop)
