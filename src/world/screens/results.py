"""In-game comparisons and end-of-match standings."""

import tkinter as tk
from tkinter import font, ttk
from tkinter.scrolledtext import ScrolledText

from ..maps.model import WorldState
from ..rules.military import actionable_units
from .preferences import settings
from .theme import INK, PANEL, action_button
from .timeline import add_timeline
from .timeline import resources as resource_totals


def statistics_tables(world: WorldState) -> list:
    """Compare current forces and unreserved resources with cumulative counters."""
    overview, production, forces, available, used = [], [], [], [], []
    for number, (player, stats) in enumerate(zip(world.players, world.statistics), 1):
        controller = "AI" if player.controller == "computer" else "Human"
        name = f"{number} · {player.name} ({controller})"
        standing = "Eliminated" if player.eliminated else "Active"
        if world.result and world.result.winner_id == player.player_id:
            standing = "Winner"
        elif world.result and not player.eliminated:
            standing = "Survived"
        army = [unit for unit in world.units if unit.controller == player.player_id]
        tiles = world.controlled_tiles(player)
        overview.append(
            (
                name,
                standing,
                len(tiles),
                len(army),
                len(actionable_units(world, player.player_id)),
                stats.units_built,
                stats.units_destroyed,
                stats.units_lost,
            )
        )
        forces.append(
            (
                name,
                sum(u.spec.terrain == "Land" for u in army),
                sum(u.spec.terrain == "Sea" for u in army),
                sum(u.health for u in army),
                sum(u.attack for u in army),
                sum(u.defence for u in army),
            )
        )
        totals = resource_totals(world, player)
        pending = ready = 0
        for tile in tiles:
            queue = world.production_at(tile)
            pending += len(queue.pending)
            ready += len(queue.ready)
        limit = world.unit_limit(player)
        count = world.unit_count(player)
        production.append(
            (name, pending, ready, f"{count}/{limit}", max(0, limit - count))
        )
        available.append((name, *(f"{value:,}" for value in totals)))
        used.append((name, f"{stats.manpower_used:,}", f"{stats.factories_used:,}"))

    return [
        (
            "Overview",
            (
                "Player",
                "Status",
                "Tiles",
                "Deployed",
                "Available",
                "Built",
                "Destroyed",
                "Lost",
            ),
            overview,
        ),
        (
            "Production",
            ("Player", "Queued", "Ready to deploy", "Units / limit", "Free slots"),
            production,
        ),
        ("Resources", ("Player", "Manpower", "Food", "Energy", "Factories"), available),
        (
            "Forces",
            ("Player", "Land units", "Ships", "Health", "Attack", "Defence"),
            forces,
        ),
        ("Capacity used", ("Player", "Manpower", "Factories"), used),
    ]


def show_match_results(
    parent: tk.Misc, world: WorldState, outcome: str, recap: str = "", frames=None
) -> None:
    """Display lifetime counters and remaining resources for each roster seat."""
    dialog = tk.Toplevel(parent)
    dialog.withdraw()
    dialog.title("Game results" if world.result else "Statistics")
    dialog.transient(parent.winfo_toplevel())
    dialog.configure(bg=PANEL, padx=14, pady=14)
    tk.Label(
        dialog,
        wraplength=min(720, dialog.winfo_screenwidth() - 100),
        justify="left",
        text=f"{outcome} · {world.victory_settings.label} · Round {world.round_number}",
        bg=PANEL,
        fg=INK,
        font=("TkDefaultFont", 14, "bold"),
    ).pack(anchor="w", pady=(0, 8))
    if world.statistics_start_round is not None:
        tk.Label(
            dialog,
            text=f"Statistics tracked since loading an older save in round {world.statistics_start_round}.",
            bg=PANEL,
            fg=INK,
            wraplength=480,
            justify="left",
        ).pack(anchor="w", pady=(0, 8))

    notebook = ttk.Notebook(dialog)
    notebook.pack(fill="both", expand=True)
    body = font.nametofont("TkDefaultFont")
    heading = font.nametofont("TkHeadingFont")
    for title, headers, rows in statistics_tables(world):
        page = ttk.Frame(notebook)
        table = ttk.Treeview(page, columns=headers, show="headings", height=len(rows))
        for index, column in enumerate(headers):
            width = (
                max(
                    heading.measure(column),
                    *(body.measure(str(row[index])) for row in rows),
                )
                + 24
            )
            table.heading(column, text=column)
            table.column(
                column,
                width=width,
                minwidth=width,
                anchor="w" if index == 0 else "center",
            )
        for row in rows:
            table.insert("", "end", values=row)
        scroll = ttk.Scrollbar(page, orient="horizontal", command=table.xview)
        table.configure(xscrollcommand=scroll.set)
        table.pack(fill="both", expand=True)
        scroll.pack(fill="x")
        notebook.add(page, text=title)

    if frames:
        add_timeline(notebook, world, frames, settings(parent).colors(world.players))
    history = ScrolledText(
        notebook,
        width=56,
        height=10,
        wrap="word",
        bg=PANEL,
        fg=INK,
        font=("TkDefaultFont", 10),
    )
    history.insert(
        "1.0",
        "\n\n".join(filter(None, (recap, *world.visible_history())))
        or "No events to report.",
    )
    history.configure(state="disabled")
    notebook.add(history.master, text="History")
    action_button(dialog, text="Close", command=dialog.destroy).pack(
        anchor="e", pady=(12, 0)
    )
    dialog.bind("<Escape>", lambda _event: dialog.destroy())
    dialog.update_idletasks()
    width = min(dialog.winfo_reqwidth(), dialog.winfo_screenwidth() - 48)
    dialog.geometry(f"{width}x{dialog.winfo_reqheight()}")
    dialog.deiconify()
    dialog.wait_visibility()
    dialog.grab_set()
