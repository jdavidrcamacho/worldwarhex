"""Resource statistics and increase buttons for the selected hex panel."""

import tkinter as tk
from typing import Callable, Optional

from ..capitals.resources import RESOURCE_FIELDS, CapitalResources
from .icons import make_icon
from .theme import INK, action_button


def build_hex_stats(
    panel: tk.Frame, on_increase: Callable[[str], None]
) -> Callable[
    [Optional[CapitalResources], bool, frozenset[str], Optional[tuple[int, int]]], None
]:
    """Build the stat rows and return their selection refresh callback."""
    background = panel.cget("bg")
    stats = tk.Frame(panel, bg=background)
    stats.grid_columnconfigure(1, weight=1)
    values, buttons = {}, {}

    for row, resource in enumerate(RESOURCE_FIELDS):
        gap = (8, 2) if resource == "energy" else (0, 2)
        icon = make_icon(stats, resource)
        name = tk.Label(
            stats,
            text=f" {resource.title()}",
            image=icon,
            compound="left",
            bg=background,
            fg=INK,
        )
        name.image = icon
        name.grid(
            row=row,
            column=0,
            sticky="w",
            pady=gap,
        )
        value = tk.Label(stats, bg=background, fg=INK)
        value.grid(row=row, column=1, sticky="e", padx=(4, 8), pady=gap)
        values[resource] = value
        button = action_button(
            stats,
            text="Increase",
            width=9,
            command=lambda name=resource: on_increase(name),
        )
        button.grid(row=row, column=2, sticky="ew", pady=gap)
        buttons[resource] = button

    def refresh(
        resources: Optional[CapitalResources],
        editable: bool,
        increased: frozenset[str],
        available: Optional[tuple[int, int]],
    ) -> None:
        """Display current resource values and enable only legal increases."""
        if resources is None:
            stats.pack_forget()
            return
        manpower, factories = available or (resources.manpower, resources.factories)
        capacity = {"manpower": manpower, "factories": factories}
        for resource, value in values.items():
            total = getattr(resources, resource)
            value.configure(
                text=f"{capacity[resource]}/{total}"
                if resource in capacity
                else str(total)
            )
            button = buttons[resource]
            if editable:
                button.configure(
                    state=tk.NORMAL
                    if resource not in increased and resources.can_increase(resource)
                    else tk.DISABLED,
                )
                button.grid()
            else:
                button.grid_remove()
        stats.pack(side="top", fill="x", padx=12, pady=(32, 0))

    return refresh
