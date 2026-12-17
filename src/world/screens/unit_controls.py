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
) -> Callable[[WorldState, Tile, bool], None]:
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
    label = tk.Label(
        controls,
        bg=background,
        fg=INK,
        justify="left",
        anchor="w",
        pady=0,
        font=("TkDefaultFont", 9),
    )
    label.pack(fill="x")
    selector = ttk.Combobox(controls, state="readonly")
    selector.pack(fill="x", pady=1)
    buttons = tk.Frame(controls, bg=background)
    buttons.pack(fill="x", pady=0)
    kinds = {
        f"[{spec.terrain.lower()}] {spec.name}": kind
        for kind, spec in UNIT_TYPES.items()
    }
    produce = action_button(
        buttons,
        compact=True,
        text="Produce",
        command=lambda: on_produce(kinds[selector.get()]),
    )
    deploy = action_button(
        buttons,
        compact=True,
        text="Deploy",
        command=lambda: on_deploy(kinds[selector.get()]),
    )
    produce.pack(side="left", padx=(0, 6))
    deploy.pack(side="left")
    selection = None
    preferences = {}
    previous_context = None

    def update(_event=None) -> None:
        """Show costs and queue counts for the selected unit kind and enable legal orders."""
        if selection is None:
            return
        world, tile, deploying = selection
        kind = kinds[selector.get()]
        preferences[world.active_player.player_id, tile] = kind
        spec = UNIT_TYPES[kind]
        queue = world.production_at(tile)
        heading.configure(
            text=f"Production · {world.player_unit_count}/{world.unit_limit(world.active_player)} units"
        )
        manpower, factories = world.available_production(tile)
        resources = world.resources_at(tile)
        rounds = resources.development_rounds(spec.manpower_cost, spec.factory_cost)
        missing = []
        if resources.manpower < spec.manpower_cost:
            missing.append(f"{spec.manpower_cost - resources.manpower:,} manpower")
        if resources.factories < spec.factory_cost:
            gap = spec.factory_cost - resources.factories
            missing.append(f"{gap} {'factory' if gap == 1 else 'factories'}")
        if not world.can_manage(tile):
            status = "Production blocked by occupation"
        elif rounds:
            status = f"Need {' and '.join(missing)}\nMin. development: {rounds} round{'s' if rounds != 1 else ''}"
        elif world.player_unit_count >= world.unit_limit(world.active_player):
            status = "Unit limit reached"
        elif not world.can_produce(tile, kind):
            status = "Capacity reserved until next round"
        else:
            status = "Ready to produce"
        label.configure(
            text=(
                f"Manpower: {manpower:,}/{spec.manpower_cost:,} · Factories: {factories}/{spec.factory_cost}\n"
                f"{status}\n"
                f"{queue.pending.count(kind)} queued · {queue.ready.count(kind)} ready"
            )
        )
        produce.configure(
            state=tk.NORMAL
            if not deploying and world.can_produce(tile, kind)
            else tk.DISABLED
        )
        deploy.configure(
            state=tk.NORMAL
            if not deploying and world.can_deploy(tile, kind)
            else tk.DISABLED
        )

    def refresh(world: WorldState, tile: Tile, deploying: bool = False) -> None:
        """Show production controls for the active player's province and filter by terrain."""
        nonlocal selection, previous_context
        if not world.can_issue_orders or world.owner(tile) is not world.active_player:
            selection = previous_context = None
            controls.pack_forget()
            return
        choices = {
            kind: name
            for name, kind in kinds.items()
            if world.supports_unit(tile, kind)
        }
        kind = preferences.get((world.active_player.player_id, tile))
        queue = world.production_at(tile)
        # Revisit completed orders without overriding a manual choice on redraw.
        context = (world.active_player.player_id, tile, world.round_number, queue.ready)
        orders = queue.ready or queue.pending
        if context != previous_context and orders and kind not in orders:
            kind = orders[-1]
        previous_context = context
        selection = world, tile, deploying
        selector.configure(
            values=list(choices.values()), state="disabled" if deploying else "readonly"
        )
        selector.set(choices.get(kind, next(iter(choices.values()))))
        update()
        controls.pack(side="top", fill="x", padx=12, pady=(3, 0))

    selector.bind("<<ComboboxSelected>>", update)
    return refresh
