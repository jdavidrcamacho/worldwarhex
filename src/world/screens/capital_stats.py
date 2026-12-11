"""Capital statistics and increase buttons for the selected hex panel."""

import tkinter as tk
from typing import Callable, Optional

from ..capitals.resources import RESOURCE_FIELDS
from ..maps.model import Player


def build_capital_stats(
    panel: tk.Frame, on_increase: Callable[[str], None]
) -> Callable[[Optional[Player]], None]:
    """Build the stat rows and return their selection refresh callback."""
    background = panel.cget("bg")
    stats = tk.Frame(panel, bg=background)
    stats.grid_columnconfigure(1, weight=1)
    values, buttons = {}, {}

    for row, resource in enumerate(RESOURCE_FIELDS):
        gap = (8, 2) if resource == "energy" else (0, 2)
        tk.Label(stats, text=resource.title(), bg=background, fg="#edf4ee").grid(
            row=row,
            column=0,
            sticky="w",
            pady=gap,
        )
        value = tk.Label(stats, bg=background, fg="#edf4ee")
        value.grid(row=row, column=1, sticky="e", padx=(4, 8), pady=gap)
        values[resource] = value
        button = tk.Button(
            stats, text="Increase", command=lambda name=resource: on_increase(name)
        )
        button.grid(row=row, column=2, sticky="ew", pady=gap)
        buttons[resource] = button

    def refresh(owner: Optional[Player]) -> None:
        if owner is None:
            stats.pack_forget()
            return
        for resource, value in values.items():
            value.configure(text=str(getattr(owner.resources, resource)))
            button = buttons[resource]
            if owner.controller == "human":
                button.configure(
                    state=tk.NORMAL
                    if owner.resources.can_increase(resource)
                    else tk.DISABLED,
                )
                button.grid()
            else:
                button.grid_remove()
        stats.pack(side="top", fill="x", padx=12, pady=(8, 0))

    return refresh
