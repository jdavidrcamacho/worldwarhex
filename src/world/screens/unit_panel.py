"""Right-side details and actions for a selected unit."""

import tkinter as tk
from typing import Callable, Optional

from ..maps.combat import territory_penalty
from ..maps.model import WorldState
from ..maps.unit_markers import marker_ink
from ..maps.units import STAT_ACTIONS, MapUnit
from .preferences import settings
from .theme import INK, MUTED, PANEL, action_button


def build_unit_panel(
    parent: tk.Frame,
    on_rename: Callable[[], None],
    on_move: Callable[[], None],
    on_delete: Callable[[], None],
    on_cancel: Callable[[], None],
    on_recover: Callable[[str], None],
    on_order: Callable[[str], None],
) -> tuple[
    tk.Frame,
    Callable[[WorldState, MapUnit, Optional[str], str], frozenset[int]],
]:
    """Build the unit details panel and return a callback for rendering the selected unit."""
    panel = tk.Frame(parent, bg=PANEL, padx=12, pady=10)
    panel.columnconfigure(1, weight=1)
    title = tk.Label(
        panel, bg=PANEL, fg=INK, font=("TkDefaultFont", 11, "bold"), anchor="w"
    )
    title.grid(row=0, column=0, columnspan=3, sticky="ew", padx=(0, 8))
    owner_label = tk.Label(panel, anchor="w", justify="left", padx=5)
    owner_label.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(3, 0))
    owner_label.bind(
        "<Configure>",
        lambda event: owner_label.configure(wraplength=max(1, event.width - 12)),
    )
    name = tk.Label(panel, bg=PANEL, fg=INK, anchor="w", justify="left")
    name.grid(row=2, column=0, columnspan=2, sticky="ew", padx=(0, 8), pady=(3, 0))
    name.bind(
        "<Configure>", lambda event: name.configure(wraplength=max(1, event.width - 4))
    )
    rename = action_button(
        panel, text="Rename", width=9, compact=True, command=on_rename
    )
    rename.grid(row=2, column=2, sticky="ew", pady=(3, 0))
    orders = tk.Frame(panel, bg=PANEL)
    orders.grid(row=3, column=0, columnspan=3, sticky="ew", pady=(8, 0))
    orders.columnconfigure((0, 1), weight=1)
    # Register once. Each configure(command=...) would allocate a new Tcl callback.
    pending = False
    action = None
    move = action_button(
        orders,
        text="Move",
        width=9,
        compact=True,
        command=lambda: on_cancel() if pending else on_move(),
    )
    move.grid(row=1, column=0, pady=(0, 6))
    delete = action_button(
        orders, text="Delete", width=9, compact=True, command=on_delete
    )
    delete.grid(row=1, column=1, pady=(0, 6))
    secondary = action_button(
        orders, width=9, compact=True, command=lambda: on_order(action)
    )
    secondary.grid(row=2, column=0)
    attack = action_button(
        orders, text="Attack", width=9, compact=True, command=lambda: on_order("attack")
    )
    attack.grid(row=2, column=1)
    status = tk.Label(
        panel, bg=PANEL, fg=MUTED, anchor="w", justify="left", wraplength=300
    )
    status.grid(row=4, column=0, columnspan=3, sticky="ew", pady=(4, 0))
    supply_label = tk.Label(panel, bg=PANEL, fg=INK, anchor="w")
    supply_label.grid(row=5, column=0, columnspan=3, sticky="ew", pady=(4, 0))
    fields = {}
    for row, (stat, label) in enumerate(STAT_ACTIONS.items(), start=6):
        tk.Label(panel, text=stat.title(), bg=PANEL, fg=INK).grid(
            row=row, column=0, sticky="w"
        )
        value = tk.Label(panel, bg=PANEL, fg=INK)
        value.grid(row=row, column=1, sticky="e", padx=8)
        button = action_button(
            panel,
            text=label,
            width=13,
            compact=True,
            command=lambda key=stat: on_recover(key),
        )
        button.grid(row=row, column=2, sticky="ew", pady=2)
        fields[stat] = (value, button)

    def refresh(
        world: WorldState, unit: MapUnit, targeting: Optional[str], combat_feedback: str
    ) -> frozenset[int]:
        """Render the unit and return the destinations of its selected order."""
        nonlocal pending, action
        tile = world.tiles[unit.tile_index]
        player_number, owner = next(
            (i, p)
            for i, p in enumerate(world.players, 1)
            if p.player_id == unit.controller
        )
        round_number = world.round_number
        editable = world.can_issue_orders and owner is world.active_player
        choosing_destination = targeting is not None
        options = {
            "move": world.movement_tiles(tile),
            "attack": world.attack_tiles(tile),
            "deploy": world.landing_tiles(tile),
        }
        can_use_secondary = (
            world.can_conquer(tile)
            if unit.spec.can_conquer
            else bool(options["deploy"])
        )
        title.configure(
            text=unit.spec.name
            + (f" · XP {unit.experience}" if unit.experience else "")
        )
        color = settings(parent).colors(world.players)[owner.player_id]
        owner_label.configure(
            text=f"{player_number} · {owner.name}",
            bg=color,
            fg=marker_ink(color),
        )
        name.configure(text=unit.name)
        pending = bool(unit.recovery or "conquer" in unit.used_actions)
        move.configure(
            text="Cancel" if pending else "Move",
            state=tk.NORMAL
            if editable and (pending or options["move"]) and not choosing_destination
            else tk.DISABLED,
        )
        delete.configure(state=tk.NORMAL if editable else tk.DISABLED)
        rename.configure(
            state=tk.NORMAL
            if editable and unit.can_use_action("rename", round_number)
            else tk.DISABLED
        )
        attack.configure(
            text="Fire" if unit.spec.fire_range else "Attack",
            state=tk.NORMAL
            if editable and not choosing_destination and options["attack"]
            else tk.DISABLED,
        )
        action = unit.secondary_action
        if action is None:
            secondary.grid_remove()
        else:
            secondary.grid()
            secondary.configure(
                text=action.title(),
                state=tk.NORMAL
                if editable and can_use_secondary and not choosing_destination
                else tk.DISABLED,
            )
        message = (
            "Choose a highlighted hex · Esc cancels" if choosing_destination else ""
        )
        if unit.deployed_round == round_number:
            message = "Move and orders available next round"
        elif "conquer" in unit.used_actions:
            message = "Conquest resolves next round"
        elif combat_feedback:
            message = combat_feedback
        elif unit.spec.fire_range and not choosing_destination:
            label = "Shore fire" if unit.kind == "destroyer" else "Fire range"
            message = f"{label}: {unit.spec.fire_range} hexes"
        supply = world.supply_level(unit)
        if unit.recovery:
            stat = unit.recovery[0]
            gain = unit.recovery_amount(stat, supply)
            message += (
                "\n" if message else ""
            ) + f"Next round: {STAT_ACTIONS[stat]} +{gain}"
        if not unit.attack and not unit.recovery:
            message += ("\n" if message else "") + "Resupply before attacking"
        penalty = territory_penalty(world, unit)
        if penalty:
            attack_penalty = territory_penalty(world, unit, attacking=True)
            message += (
                "\n" if message else ""
            ) + f"Attack −{attack_penalty:g}% · Defence −{penalty:g}%"
        supply_label.configure(text=f"Supply: {supply.label}")
        status.configure(text=message)
        for stat, (value, button) in fields.items():
            value.configure(text=f"{getattr(unit, stat)}/{unit.stat_limit(stat)}")
            if unit.has_recovery_action(stat):
                enabled = (
                    editable
                    and not choosing_destination
                    and world.can_recover(unit, stat)
                )
                gain = unit.recovery_amount(stat, supply) if enabled else 0
                button.configure(
                    text=STAT_ACTIONS[stat] + (f" +{gain}" if gain else ""),
                    state=tk.NORMAL if enabled else tk.DISABLED,
                )
                button.grid()
            else:
                button.grid_remove()

        return frozenset(options.get(targeting, ()))

    return panel, refresh
