"""Editable player slots in the new-world form."""

import tkinter as tk
from tkinter import ttk
from typing import Callable

from ..maps.player_setup import (
    DEFAULT_COMPUTER,
    DEFAULT_PLAYER,
    MAX_PLAYERS,
    MIN_PLAYERS,
    PERSONALITIES,
    PLAYER_COLORS,
    PlayerSetup,
)
from ..maps.unit_markers import marker_ink
from .theme import INK, PANEL, action_button


def build_player_roster(
    parent: tk.Frame,
    on_resize: Callable[[int], None],
) -> tuple[Callable[[], tuple[PlayerSetup, ...]], Callable[[int], None]]:
    """Build editable roster rows and return a callback that reads players."""
    choices = {"Human": ("human", "balanced")}
    for style in PERSONALITIES:
        choices[f"Computer · {style.title()}"] = ("computer", style)
    table = tk.Frame(parent, bg=PANEL)
    table.pack(fill="x")
    table.columnconfigure(1, weight=1)
    table.columnconfigure(3, weight=1)
    for column, title in enumerate(("#", "Name", "Color", "Controller")):
        tk.Label(table, text=title, bg=PANEL, fg=INK).grid(
            row=0, column=column, sticky="w"
        )
    rows = []

    def refresh_colors(_event=None) -> None:
        """Show each seat number on its color and reserve the choice for that row."""
        used = {color.get() for _, _, color, _ in rows}
        for badge, _, color, _ in rows:
            selected = color.get()
            shade = PLAYER_COLORS[selected]
            badge.configure(bg=shade, fg=marker_ink(shade))
            color.configure(
                values=tuple(
                    name
                    for name in PLAYER_COLORS
                    if name == selected or name not in used
                )
            )

    def update_buttons() -> None:
        """Refresh the buttons for the current roster size."""
        refresh_colors()
        on_resize(len(rows))
        add_button.configure(
            state=tk.NORMAL if len(rows) < MAX_PLAYERS else tk.DISABLED
        )
        remove_button.configure(
            state=tk.NORMAL if len(rows) > MIN_PLAYERS else tk.DISABLED
        )

    def add_row(defaults: PlayerSetup) -> None:
        """Create and display one player row using the supplied defaults."""
        row = len(rows) + 1
        name = tk.Entry(table, width=19, fg=INK, insertbackground=INK)
        name.insert(0, defaults.name)
        color = ttk.Combobox(
            table, values=tuple(PLAYER_COLORS), state="readonly", width=9
        )
        color.set(defaults.color)
        color.bind("<<ComboboxSelected>>", refresh_colors)
        controller = ttk.Combobox(
            table,
            values=tuple(choices),
            state="readonly",
            width=22,
        )
        controller.set(
            "Human"
            if defaults.controller == "human"
            else f"Computer · {defaults.personality.title()}"
        )
        fields = (
            tk.Label(table, text=str(row), width=3, relief="solid", borderwidth=1),
            name,
            color,
            controller,
        )
        for column, field in enumerate(fields):
            field.grid(
                row=row,
                column=column,
                sticky="ew",
                padx=(0, 8 if column < 3 else 0),
                pady=1,
            )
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
    actions.pack(fill="x", pady=(5, 7))
    add_button = action_button(actions, text="Add player", command=add_player)
    add_button.pack(side="left", padx=(0, 6))
    remove_button = action_button(actions, text="Remove last", command=remove_player)
    remove_button.pack(side="left")
    for defaults in (DEFAULT_PLAYER, DEFAULT_COMPUTER):
        add_row(defaults)

    def read_roster() -> tuple[PlayerSetup, ...]:
        """Return validated players in roster order."""
        return tuple(
            PlayerSetup(name.get(), color.get(), *choices[controller.get()])
            for _, name, color, controller in rows
        )

    def space_rows(gap: int) -> None:
        for i in range(1, len(rows) + 1):
            table.rowconfigure(i, pad=gap)
        actions.pack_configure(pady=(5 + gap, 7 + gap))

    return read_roster, space_rows
