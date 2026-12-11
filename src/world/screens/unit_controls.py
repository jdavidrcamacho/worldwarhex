"""Production and deployment controls in the selected land hex panel."""

import tkinter as tk
from typing import Callable

from ..maps.hexes import Tile
from ..maps.model import WorldState
from ..maps.production import UNIT_LABELS
from .icons import make_icon
from .theme import INK, action_button


def build_unit_controls(
    panel: tk.Frame, on_produce: Callable[[str], None], on_deploy: Callable[[str], None]
) -> Callable[[WorldState, Tile], None]:
    background = panel.cget("bg")
    controls = tk.Frame(panel, bg=background)
    controls.grid_columnconfigure(0, weight=1)
    capacity = tk.Label(controls, bg=background, fg=INK, anchor="w")
    capacity.grid(row=0, column=0, sticky="ew", pady=(0, 6))
    rows = {}
    for index, (kind, title) in enumerate(UNIT_LABELS.items(), start=1):
        row = tk.Frame(controls, bg=background)
        row.grid(row=index, column=0, sticky="ew", pady=(0, 6))
        row.grid_columnconfigure(0, weight=1)
        icon = make_icon(row, kind)
        label = tk.Label(
            row,
            text=f" {title}",
            image=icon,
            compound="left",
            bg=background,
            fg=INK,
            justify="left",
            padx=4,
        )
        label.image = icon
        label.grid(row=0, column=0, rowspan=2, sticky="w")
        produce = action_button(
            row, text="Produce", width=9, command=lambda unit=kind: on_produce(unit)
        )
        deploy = action_button(
            row, text="Deploy", width=9, command=lambda unit=kind: on_deploy(unit)
        )
        produce.grid(row=0, column=1, sticky="ew")
        deploy.grid(row=1, column=1, sticky="ew")
        rows[kind] = row, label, produce, deploy

    def refresh(world: WorldState, tile: Tile) -> None:
        if tile.terrain != "Land":
            controls.pack_forget()
            return
        owned = world.owner(tile) is world.active_player
        if owned:
            text = f"Units: {world.player_unit_count}/{world.active_player.unit_limit}"
            capacity.configure(text=text)
            capacity.grid()
        else:
            capacity.grid_remove()
        for kind, (row, label, produce, deploy) in rows.items():
            if not world.supports_unit(tile, kind):
                row.grid_remove()
                continue
            title = UNIT_LABELS[kind]
            if owned:
                production = world.production_at(tile)
                pending = production.pending.count(kind)
                ready = production.ready.count(kind)
                title += f"\n{pending} queued · {ready} ready"
            label.configure(text=f" {title}")
            produce.configure(
                state=tk.NORMAL
                if owned and world.can_produce(tile, kind)
                else tk.DISABLED
            )
            deploy.configure(
                state=tk.NORMAL
                if owned and world.can_deploy(tile, kind)
                else tk.DISABLED
            )
            row.grid()
        controls.pack(side="top", fill="x", padx=12, pady=(16, 0))

    return refresh
