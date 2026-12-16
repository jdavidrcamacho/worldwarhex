"""End-of-match standings and statistics."""

import tkinter as tk
from tkinter import ttk
from tkinter.scrolledtext import ScrolledText

from ..capitals.resources import RESOURCE_FIELDS
from ..maps.model import WorldState
from .theme import INK, PANEL, action_button


def show_match_results(parent: tk.Misc, world: WorldState, outcome: str) -> None:
    """Display lifetime counters and remaining resources for each roster seat."""
    dialog = tk.Toplevel(parent)
    dialog.title("Game results" if world.result else "Player statistics")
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
    units, available, used, forces = [], [], [], []
    for number, (player, stats) in enumerate(zip(world.players, world.statistics), 1):
        name = f"{number} · {player.name}"
        standing = (
            "Eliminated"
            if player.eliminated
            else ("Winner" if world.result else "Active")
        )
        army = [unit for unit in world.units if unit.controller == player.player_id]
        forces.append(
            (
                name,
                len(world.controlled_tiles(player)),
                len(army),
                sum(u.health for u in army),
                sum(u.attack for u in army),
            )
        )
        units.append(
            (
                name,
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
        available.append((name, *(f"{value:,}" for value in totals.values())))
        used.append((name, f"{stats.manpower_used:,}", f"{stats.factories_used:,}"))

    for title, headers, rows in (
        ("Forces", ("Player", "Land", "Deployed", "Health", "Attack"), forces),
        ("Units", ("Player", "Standing", "Built", "Destroyed", "Lost"), units),
        (
            "Resources",
            ("Player", "Manpower", "Food", "Energy", "Factories"),
            available,
        ),
        ("Capacity used", ("Player", "Manpower", "Factories"), used),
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
        "1.0", "\n\n".join(world.visible_history()) or "No events to report."
    )
    history.configure(state="disabled")
    notebook.add(history.master, text="History")
    action_button(dialog, text="Close", command=dialog.destroy).pack(
        anchor="e", pady=(12, 0)
    )
    dialog.bind("<Escape>", lambda _event: dialog.destroy())
    dialog.wait_visibility()
    dialog.grab_set()
