"""Resource statistics and increase buttons for the selected hex panel."""

import tkinter as tk
from typing import Callable, Optional

from ..capitals.resources import CONSTRUCTION_MANPOWER, CapitalResources
from ..rules.economy import ROUND_INCREASE_LIMIT
from .icons import make_icon
from .theme import INK, MUTED, action_button


def build_hex_stats(
    panel: tk.Frame, on_increase: Callable[[tuple[str, ...]], None]
) -> Callable[
    [Optional[CapitalResources], bool, frozenset[str], Optional[tuple[int, int]], int],
    None,
]:
    """Build the stat rows and return their selection refresh callback."""
    background = panel.cget("bg")
    stats = tk.Frame(
        panel,
        bg=background,
        highlightbackground="#cee0df",
        highlightthickness=1,
        padx=7,
    )
    stats.grid_columnconfigure(1, weight=1)
    values, buttons = {}, {}

    tk.Label(
        stats,
        text="Resources",
        bg=background,
        fg=INK,
        font=("TkDefaultFont", 10, "bold"),
    ).grid(row=0, column=0, sticky="w", pady=(1, 2))
    resource_order = ("food", "energy", "manpower", "factories")
    for row, resource in enumerate(resource_order, start=1):
        gap = (0, 0)
        icon = make_icon(stats, resource)
        cost = CONSTRUCTION_MANPOWER.get(resource)
        caption = f" {resource.title()}" + (f" · {cost} MP" if cost else "")
        name = tk.Label(
            stats,
            text=caption,
            font=("TkDefaultFont", 9),
            image=icon,
            compound="left",
            bg=background,
            fg=INK,
        )
        name.image = icon
        # Cost labels can share the space before their short, right-aligned values.
        # Keep the manpower row wide enough for a four-digit available/total pair.
        name.grid(
            row=row,
            column=0,
            columnspan=2 if cost else 1,
            sticky="w",
            pady=gap,
        )
        value = tk.Label(stats, bg=background, fg=INK, font=("TkDefaultFont", 9))
        value.grid(row=row, column=1, sticky="e", padx=(1, 3), pady=gap)
        values[resource] = value
        button = action_button(
            stats,
            text="Increase",
            width=8,
            compact=True,
            command=lambda name=resource: on_increase((name,)),
        )
        button.grid(row=row, column=2, sticky="ew", pady=gap)
        buttons[resource] = button

    increase_all = action_button(
        stats,
        text="Increase all",
        width=0,
        compact=True,
        # Grow the workforce before spending it on industry.
        command=lambda: on_increase(("food", "manpower", "energy", "factories")),
    )
    increase_all.grid(
        row=len(resource_order) + 1, column=1, columnspan=2, sticky="e", pady=(2, 2)
    )
    budget = tk.Label(stats, bg=background, fg=MUTED, anchor="e")
    budget.grid(row=0, column=1, columnspan=2, sticky="e")

    def refresh(
        resources: Optional[CapitalResources],
        editable: bool,
        increased: frozenset[str],
        available: Optional[tuple[int, int]],
        remaining: int,
    ) -> None:
        """Display current resource values and enable only legal increases."""
        if resources is None:
            stats.pack_forget()
            return
        manpower, factories = available or (resources.manpower, resources.factories)
        capacity = {"manpower": manpower, "factories": factories}
        can_increase_any = False
        for resource, value in values.items():
            total = getattr(resources, resource)
            value.configure(
                text=f"{capacity[resource]}/{total}"
                if resource in capacity
                else str(total)
            )
            button = buttons[resource]
            if editable:
                can_increase = (
                    remaining > 0
                    and resource not in increased
                    and resources.can_increase(resource, manpower)
                )
                can_increase_any |= can_increase
                button.configure(
                    text=f"+{resources.increase_amount(resource)}"
                    if can_increase
                    else "Increase",
                    state=tk.NORMAL if can_increase else tk.DISABLED,
                )
                button.grid()
            else:
                button.grid_remove()
        if editable:
            budget.configure(text=f"Increases left: {remaining}/{ROUND_INCREASE_LIMIT}")
            budget.grid()
            increase_all.configure(state=tk.NORMAL if can_increase_any else tk.DISABLED)
            increase_all.grid()
        else:
            budget.grid_remove()
            increase_all.grid_remove()
        stats.pack(side="top", fill="x", padx=12, pady=(7, 0))

    return refresh
