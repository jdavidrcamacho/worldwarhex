"""Editable player slots in the new-world form."""

import tkinter as tk
from tkinter import ttk
from typing import Callable, Optional

from ..maps.player_setup import (
    CONTROLLERS,
    DEFAULT_COMPUTER,
    DEFAULT_PLAYER,
    MAX_PLAYERS,
    MIN_PLAYERS,
    PLAYER_COLORS,
    PlayerSetup,
)
from .theme import INK, PANEL, action_button


def build_player_roster(
    parent: tk.Frame,
) -> Callable[[], tuple[tuple[PlayerSetup, ...], Optional[int]]]:
    """Build editable roster rows and return a callback that reads players and the opener."""
    table = tk.Frame(parent, bg=PANEL)
    table.pack(fill="x")
    for column, title in enumerate(("#", "Name", "Color", "Controller")):
        tk.Label(table, text=title, bg=PANEL, fg=INK).grid(
            row=0, column=column, sticky="w"
        )
    rows = []

    def update_buttons() -> None:
        """Refresh roster size limits and keep the opening-seat choice valid."""
        add_button.configure(
            state=tk.NORMAL if len(rows) < MAX_PLAYERS else tk.DISABLED
        )
        remove_button.configure(
            state=tk.NORMAL if len(rows) > MIN_PLAYERS else tk.DISABLED
        )

        selected = first.current()
        first.configure(
            values=("Random", *(f"Player {i}" for i in range(1, len(rows) + 1)))
        )
        first.current(selected if 0 <= selected <= len(rows) else 0)

    def add_row(defaults: PlayerSetup) -> None:
        """Create and display one player row using the supplied defaults."""
        row = len(rows) + 1
        name = tk.Entry(table, width=19, fg=INK, insertbackground=INK)
        name.insert(0, defaults.name)
        color = ttk.Combobox(
            table, values=tuple(PLAYER_COLORS), state="readonly", width=9
        )
        color.set(defaults.color)
        controller = ttk.Combobox(
            table,
            values=tuple(kind.title() for kind in CONTROLLERS),
            state="readonly",
            width=10,
        )
        controller.set(defaults.controller.title())
        fields = (
            tk.Label(table, text=str(row), bg=PANEL, fg=INK),
            name,
            color,
            controller,
        )
        for column, field in enumerate(fields):
            field.grid(row=row, column=column, sticky="w", padx=(0, 8), pady=3)
        rows.append(fields)
        update_buttons()

    def add_player() -> None:
        """Append a player with an unused palette color when a slot is available."""
        if len(rows) < MAX_PLAYERS:
            used = {color.get() for _, _, color, _ in rows}
            color = next(choice for choice in PLAYER_COLORS if choice not in used)
            add_row(PlayerSetup(f"Player {len(rows) + 1}", color, "computer"))

    def remove_player() -> None:
        """Remove the last editable player row if the minimum roster size is preserved."""
        if len(rows) > MIN_PLAYERS:
            for field in rows.pop():
                field.destroy()
            update_buttons()

    actions = tk.Frame(parent, bg=PANEL)
    actions.pack(fill="x", pady=(8, 12))
    add_button = action_button(actions, text="Add player", command=add_player)
    add_button.pack(side="left", padx=(0, 6))
    remove_button = action_button(actions, text="Remove last", command=remove_player)
    remove_button.pack(side="left")
    tk.Label(actions, text="Goes first", bg=PANEL, fg=INK).pack(
        side="left", padx=(14, 6)
    )
    first = ttk.Combobox(actions, state="readonly", width=10)
    first.pack(side="left")
    for defaults in (DEFAULT_PLAYER, DEFAULT_COMPUTER):
        add_row(defaults)

    def read_roster() -> tuple[tuple[PlayerSetup, ...], Optional[int]]:
        """Return validated players and the opening seat as an index or None for Random."""
        roster = tuple(
            PlayerSetup(name.get(), color.get(), controller.get().lower())
            for _, name, color, controller in rows
        )

        selected = first.current()
        return roster, selected - 1 if selected > 0 else None

    return read_roster
