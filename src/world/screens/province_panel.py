"""Right-side details and controls for a selected province."""

import tkinter as tk
from tkinter import font
from typing import Callable

from ..maps.hexes import DEFENCE_BONUS, Tile
from ..maps.model import WorldState
from .hex_stats import build_hex_stats
from .theme import INK, MUTED, PANEL, action_button
from .unit_controls import build_unit_controls


def build_province_panel(
    parent: tk.Frame,
    on_rename: Callable[[], None],
    on_increase: Callable[[tuple[str, ...]], None],
    on_produce: Callable[[str], None],
    on_deploy: Callable[[str], None],
) -> tuple[tk.Frame, Callable[[WorldState, Tile, str, bool], None]]:
    """Build the province panel and return its selection refresh callback."""
    province = tk.Frame(parent, bg=PANEL)
    title_row = tk.Frame(province, bg=PANEL)
    title_row.pack(side="top", fill="x", padx=12, pady=(10, 0))
    title_text = tk.Frame(title_row, bg=PANEL)
    title_text.pack(side="left", fill="x", expand=True, anchor="n")
    title = tk.Label(title_text, bg=PANEL, fg=INK, font=("TkDefaultFont", 11, "bold"))
    title.pack(fill="x")
    bonuses = tk.Label(title_text, bg=PANEL, fg=INK)
    owner_label = tk.Label(title_text, bg=PANEL, fg=MUTED)
    status = tk.Label(province, bg=PANEL, fg=INK, justify="left", wraplength=300)
    rename = action_button(title_row, text="Rename", command=on_rename, width=9)
    refresh_stats = build_hex_stats(province, on_increase)
    refresh_units = build_unit_controls(province, on_produce, on_deploy)
    captions = {title: "", owner_label: ""}
    fonts = {label: font.Font(font=label.cget("font")) for label in captions}
    tooltip = None

    def fit_title(_event=None) -> None:
        """Keep names on one line so they cannot push orders out of the panel."""
        width = max(1, title_text.winfo_width() - 6)
        for label, caption in captions.items():
            face = fonts[label]
            shortened = caption
            while shortened and face.measure(shortened) > width:
                shortened = shortened[:-2].rstrip() + "…" if len(shortened) > 1 else ""
            label.configure(text=shortened)

    def hide_full_name(_event=None) -> None:
        """Dismiss the name tooltip when the pointer leaves or the province changes."""
        nonlocal tooltip
        if tooltip is not None:
            tooltip.destroy()
            tooltip = None

    def show_full_name(event: tk.Event) -> None:
        """Show the full caption when the panel has shortened the hovered label."""
        nonlocal tooltip
        label = event.widget
        caption = captions[label]
        if caption == label.cget("text"):
            return
        hide_full_name()
        tooltip = tk.Toplevel(province)
        tooltip.overrideredirect(True)
        tooltip.geometry(
            f"+{label.winfo_rootx()}+{label.winfo_rooty() + label.winfo_height()}"
        )
        tk.Label(
            tooltip,
            text=caption,
            fg=PANEL,
            bg=INK,
            padx=6,
            pady=3,
            justify="left",
            wraplength=250,
        ).pack()

    title_text.bind("<Configure>", fit_title)
    for label in captions:
        label.bind("<Enter>", show_full_name)
        label.bind("<Leave>", hide_full_name)
        label.bind("<Unmap>", hide_full_name)

    def refresh(
        world: WorldState, tile: Tile, message: str, deploying: bool = False
    ) -> None:
        """Show the province's current control, resources, and available actions."""
        owner = world.owner(tile)
        capital = world.capital_player(tile)
        editable = (
            world.can_issue_orders
            and owner is world.active_player
            and world.can_manage(tile)
        )
        hide_full_name()
        captions[title] = capital.capital_name if capital else tile.terrain
        if tile.feature:
            cover = DEFENCE_BONUS[tile.feature]
            captions[title] = f"{tile.feature} · Defence bonus"
            bonuses.configure(
                text=f"Infantry +{cover['infantry']} · Tank +{cover['tank']} · Artillery +{cover['artillery']}"
            )
            bonuses.pack(fill="x", after=title)
        else:
            bonuses.pack_forget()
        captions[owner_label] = f"({owner.name})" if owner else ""
        if owner:
            owner_label.pack(fill="x")
        else:
            owner_label.pack_forget()
        if editable and capital:
            rename.pack(side="right", before=title_text, padx=(12, 0), anchor="n")
        else:
            rename.pack_forget()
        fit_title()

        resources = world.resources_at(tile)
        available = (
            world.available_production(tile)
            if editable and resources is not None
            else None
        )
        remaining = (
            world.remaining_increases(world.active_player.player_id) if editable else 0
        )
        refresh_stats(
            resources, editable, world.increases_at(tile), available, remaining
        )
        refresh_units(world, tile, deploying)
        if not message and owner and not world.result and not world.can_manage(tile):
            message = "Occupied by an enemy unit"
        if message:
            status.configure(text=message)
            status.pack(fill="x", padx=12, pady=(12, 0), after=title_row)
        else:
            status.pack_forget()

    return province, refresh
