"""End-of-match standings and statistics."""

import tkinter as tk
from tkinter import ttk

from ..capitals.resources import RESOURCE_FIELDS
from ..maps.model import WorldState
from .theme import INK, PANEL, action_button


def show_match_results(parent: tk.Misc, world: WorldState, outcome: str) -> None:
    """Display lifetime counters and remaining resources for each roster seat."""
    dialog = tk.Toplevel(parent)
    dialog.title("Game results")
    dialog.transient(parent.winfo_toplevel())
    dialog.configure(bg=PANEL, padx=14, pady=14)
    tk.Label(
        dialog,
        text=f"{outcome} · Round {world.round_number}",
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
    units, available, used = [], [], []
    for player, stats in zip(world.players, world.statistics):
        standing = "Eliminated" if player.eliminated else "Winner"
        units.append(
            (
                player.name,
                standing,
                stats.units_built,
                stats.units_destroyed,
                stats.units_lost,
            )
        )
        totals = dict.fromkeys(RESOURCE_FIELDS, 0)
        for tile in world.controlled_tiles(player):
            resources = world.resources_at(tile)
            manpower, factories = world.available_production(tile)
            totals["manpower"] += manpower
            totals["factories"] += factories
            totals["food"] += resources.food
            totals["energy"] += resources.energy
        available.append((player.name, *(f"{value:,}" for value in totals.values())))
        used.append(
            (player.name, f"{stats.manpower_used:,}", f"{stats.factories_used:,}")
        )

    for title, headers, rows in (
        ("Units", ("Player", "Standing", "Built", "Destroyed", "Lost"), units),
        (
            "Resources available",
            ("Player", "Manpower", "Food", "Energy", "Factories"),
            available,
        ),
        ("Production capacity used", ("Player", "Manpower", "Factories"), used),
    ):
        table = ttk.Treeview(
            notebook, columns=headers, show="headings", height=len(rows)
        )
        for column in headers:
            table.heading(column, text=column)
            table.column(
                column,
                width=172 if column == "Player" else 86,
                anchor="w" if column == "Player" else "center",
            )
        for row in rows:
            table.insert("", "end", values=row)
        notebook.add(table, text=title)

    action_button(dialog, text="Close", command=dialog.destroy).pack(
        anchor="e", pady=(12, 0)
    )
    dialog.bind("<Escape>", lambda _event: dialog.destroy())
    dialog.wait_visibility()
    dialog.grab_set()
