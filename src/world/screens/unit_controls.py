"""Unit selection, production and deployment for a land province."""

import tkinter as tk
from tkinter import ttk
from typing import Callable

from ..maps.hexes import Tile
from ..maps.model import WorldState
from ..maps.unit_types import UNIT_TYPES
from .theme import INK, action_button


def build_unit_controls(
    panel: tk.Frame, on_produce: Callable[[str], None], on_deploy: Callable[[str], None]
) -> Callable[[WorldState, Tile], None]:
    """Create the production selector and return a callback to refresh it for a province."""
    background = panel.cget("bg")
    controls = tk.Frame(
        panel,
        bg=background,
        highlightbackground="#cee0df",
        highlightthickness=1,
        padx=7,
    )
    heading = tk.Label(
        controls, bg=background, fg=INK, anchor="w", font=("TkDefaultFont", 10, "bold")
    )
    heading.pack(fill="x")
    label = tk.Label(controls, bg=background, fg=INK, justify="left", anchor="w")
    label.pack(fill="x")
    selector = ttk.Combobox(controls, state="readonly")
    selector.pack(fill="x", pady=4)
    buttons = tk.Frame(controls, bg=background)
    buttons.pack(fill="x", pady=(0, 2))
    kinds = {
        f"[{spec.terrain.lower()}] {spec.name}": kind
        for kind, spec in UNIT_TYPES.items()
    }
    produce = action_button(
        buttons, text="Produce", command=lambda: on_produce(kinds[selector.get()])
    )
    deploy = action_button(
        buttons, text="Deploy", command=lambda: on_deploy(kinds[selector.get()])
    )
    produce.pack(side="left", padx=(0, 6))
    deploy.pack(side="left")
    selection = None

    def update(_event=None) -> None:
        """Show costs and queue counts for the selected unit kind and enable legal orders."""
        if selection is None:
            return
        world, tile = selection
        kind = kinds[selector.get()]
        spec = UNIT_TYPES[kind]
        queue = world.production_at(tile)
        heading.configure(
            text=f"Production · {world.player_unit_count}/{world.unit_limit(world.active_player)} units"
        )
        label.configure(
            text=(
                f"{spec.manpower_cost:,} manpower · {spec.factory_cost} factories\n"
                f"{queue.pending.count(kind)} queued · {queue.ready.count(kind)} ready"
            )
        )
        produce.configure(
            state=tk.NORMAL if world.can_produce(tile, kind) else tk.DISABLED
        )
        deploy.configure(
            state=tk.NORMAL if world.can_deploy(tile, kind) else tk.DISABLED
        )

    def refresh(world: WorldState, tile: Tile) -> None:
        """Show production controls for the active player's province and filter by terrain."""
        nonlocal selection
        if not world.can_issue_orders or world.owner(tile) is not world.active_player:
            selection = None
            controls.pack_forget()
            return
        selection = world, tile
        choices = [
            name for name, kind in kinds.items() if world.supports_unit(tile, kind)
        ]
        selector.configure(values=choices)
        if selector.get() not in choices:
            selector.set(choices[0])
        update()
        controls.pack(side="top", fill="x", padx=12, pady=(7, 0))

    selector.bind("<<ComboboxSelected>>", update)
    return refresh
