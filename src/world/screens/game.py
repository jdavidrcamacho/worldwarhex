"""Build the in-game screen and handle hex selection."""

import tkinter as tk
from dataclasses import replace
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog
from typing import Callable

from ..capitals.names import validate_city_name
from ..maps.canvas import draw_map
from ..maps.model import WorldState
from ..maps.viewport import MapViewport
from ..save_file import save_world
from .hex_stats import build_hex_stats
from .map_navigation import bind_map_navigation
from .panel_resize import DEFAULT_PANEL_WIDTH, build_panel_divider
from .theme import BACKGROUND, INK, MUTED, PANEL, action_button
from .unit_controls import build_unit_controls


def show_game(
    screen: tk.Frame, world: WorldState, on_exit: Callable[[], None], save_path: Path
) -> None:
    """Populate the game screen with a map and its controls."""
    header = tk.Frame(screen, bg=BACKGROUND)
    header.pack(fill="x", padx=24, pady=(16, 8))
    tk.Label(
        header,
        text="World",
        bg=BACKGROUND,
        fg=INK,
        font=("TkDefaultFont", 24, "bold"),
    ).pack(side="left")
    round_label = tk.Label(
        header, text=f"Round {world.round_number}", bg=BACKGROUND, fg=INK
    )
    footer = tk.Frame(screen, bg=BACKGROUND)
    footer.pack(side="bottom", fill="x", padx=24, pady=(8, 16))
    map_area = tk.Frame(screen, bg=BACKGROUND)
    map_area.pack(fill="both", expand=True)
    canvas = tk.Canvas(map_area, bg=BACKGROUND, highlightthickness=0)
    panel = tk.Frame(map_area, bg=PANEL, width=DEFAULT_PANEL_WIDTH)
    panel.pack_propagate(False)
    show_panel, hide_panel = build_panel_divider(map_area, canvas, panel)
    title_row = tk.Frame(panel, bg=PANEL)
    title_text = tk.Frame(title_row, bg=PANEL)
    panel_title = tk.Label(
        title_text, bg=PANEL, fg=INK, font=("TkDefaultFont", 11, "bold")
    )
    owner_label = tk.Label(
        title_text,
        bg=PANEL,
        fg=MUTED,
    )

    selected_tile = None
    tile_items = {}
    viewport = MapViewport(world.tiles)

    def redraw(_event=None) -> None:
        nonlocal tile_items
        tile_items = draw_map(
            canvas, world.tiles, world.players, selected_tile, viewport
        )

    def refresh_resources_and_units() -> None:
        if selected_tile is None:
            return
        owner = next((p for p in world.players if p.start is selected_tile), None)
        resources = owner.resources if owner else selected_tile.resources
        editable = owner is not None and owner.controller == "human"
        available = None
        if editable and resources is not None:
            available = world.production.available(
                resources.manpower, resources.factories
            )
        refresh_stats(resources, editable, world.increased_resources, available)
        refresh_units(world, selected_tile)

    def select_tile(event: tk.Event) -> None:
        nonlocal selected_tile
        items = canvas.find_overlapping(event.x, event.y, event.x, event.y)
        if items:
            selected_tile = tile_items[items[-1]]
            owner = next((p for p in world.players if p.start is selected_tile), None)
            panel_title.configure(
                text=owner.capital_name if owner else selected_tile.terrain
            )
            if owner:
                owner_label.configure(text=f"({owner.name})")
                owner_label.pack(fill="x")
            else:
                owner_label.pack_forget()
            if owner and owner.controller == "human":
                rename_button.pack(
                    side="right", before=title_text, padx=(12, 0), anchor="n"
                )
            else:
                rename_button.pack_forget()
            refresh_resources_and_units()
            show_panel()
            redraw()

    def close_panel() -> None:
        nonlocal selected_tile
        selected_tile = None
        hide_panel()
        redraw()

    def rename_capital() -> None:
        nonlocal world
        human, computer = world.players
        name = simpledialog.askstring(
            "Rename capital",
            "City name",
            initialvalue=human.capital_name,
            parent=screen,
        )
        if name is None:
            return
        try:
            name = validate_city_name(name)
        except ValueError as error:
            messagebox.showerror("Could not rename capital", str(error), parent=screen)
            return
        world = replace(world, players=(replace(human, capital_name=name), computer))
        panel_title.configure(text=name)

    def increase_resource(resource: str) -> None:
        nonlocal world
        if selected_tile is world.players[0].start:
            world = world.increase_resource(resource)
            refresh_resources_and_units()

    def produce_unit(unit: str) -> None:
        nonlocal world
        if selected_tile is not None:
            world = world.produce(selected_tile, unit)
            refresh_resources_and_units()

    def deploy_unit(unit: str) -> None:
        nonlocal world
        if selected_tile is not None:
            world = world.deploy(selected_tile, unit)
            refresh_resources_and_units()

    def next_round() -> None:
        nonlocal world
        world = world.next_round()
        round_label.configure(text=f"Round {world.round_number}")
        refresh_resources_and_units()

    def save_game() -> None:
        filename = filedialog.asksaveasfilename(
            parent=screen,
            title="Save game",
            initialfile=save_path.name,
            initialdir=save_path.parent,
            defaultextension=".json",
            filetypes=[("World save", "*.json")],
        )
        if filename:
            try:
                save_world(Path(filename), world)
            except OSError as error:
                messagebox.showerror("Could not save game", str(error), parent=screen)

    action_button(header, text="Next round", command=next_round, primary=True).pack(
        side="right"
    )
    round_label.pack(side="right", padx=(0, 8))
    action_button(footer, text="Exit", command=on_exit).pack(side="right")
    action_button(footer, text="Save game", command=save_game).pack(
        side="right", padx=(0, 8)
    )
    title_row.pack(side="top", fill="x", padx=12, pady=(16, 0))
    title_text.pack(side="left", fill="x", expand=True, anchor="n")
    panel_title.pack(fill="x")

    def wrap_title(event: tk.Event) -> None:
        width = max(1, event.width - 4)
        panel_title.configure(wraplength=width)
        owner_label.configure(wraplength=width)

    title_text.bind("<Configure>", wrap_title)
    rename_button = action_button(
        title_row, text="Rename", command=rename_capital, width=9
    )
    action_button(panel, text="Close", command=close_panel).pack(
        side="bottom", anchor="w", padx=12, pady=(4, 12)
    )
    refresh_stats = build_hex_stats(panel, increase_resource)
    refresh_units = build_unit_controls(panel, produce_unit, deploy_unit)
    canvas.pack(side="left", fill="both", expand=True)
    canvas.bind("<Configure>", redraw)
    canvas.bind("<Button-1>", select_tile)
    bind_map_navigation(canvas, footer, viewport, redraw)
