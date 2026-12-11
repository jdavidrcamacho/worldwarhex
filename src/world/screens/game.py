"""Build the in-game screen and handle hex selection."""

import tkinter as tk
from dataclasses import replace
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog
from typing import Callable

from ..capitals.names import validate_city_name
from ..maps.canvas import draw_map
from ..maps.model import WorldState
from ..save_file import save_world
from .capital_stats import build_capital_stats


def show_game(
    screen: tk.Frame, world: WorldState, on_exit: Callable[[], None], save_path: Path
) -> None:
    """Populate the game screen with a map and its controls."""
    header = tk.Frame(screen, bg="#16262e")
    header.pack(fill="x", padx=24, pady=(16, 8))
    tk.Label(
        header,
        text="World",
        bg="#16262e",
        fg="#edf4ee",
        font=("TkDefaultFont", 24, "bold"),
    ).pack(side="left")
    round_label = tk.Label(
        header, text=f"Round {world.round_number}", bg="#16262e", fg="#edf4ee"
    )
    footer = tk.Frame(screen, bg="#16262e")
    footer.pack(side="bottom", fill="x", padx=24, pady=(8, 16))
    map_area = tk.Frame(screen, bg="#16262e")
    map_area.pack(fill="both", expand=True)
    canvas = tk.Canvas(map_area, bg="#16262e", highlightthickness=0)
    panel = tk.Frame(map_area, bg="#213741", width=240)
    panel.pack_propagate(False)
    title_row = tk.Frame(panel, bg="#213741")
    panel_title = tk.Label(
        title_row, bg="#213741", fg="#edf4ee", anchor="w", justify="left"
    )

    selected_tile = None
    tile_items = {}

    def redraw(_event=None) -> None:
        nonlocal tile_items
        tile_items = draw_map(canvas, world.tiles, world.players, selected_tile)

    def select_tile(event: tk.Event) -> None:
        nonlocal selected_tile
        items = canvas.find_overlapping(event.x, event.y, event.x, event.y)
        if items:
            selected_tile = tile_items[items[-1]]
            owner = next((p for p in world.players if p.start is selected_tile), None)
            panel_title.configure(
                text=owner.capital_name if owner else selected_tile.terrain
            )
            if owner and owner.controller == "human":
                rename_button.pack(
                    side="right", before=panel_title, padx=(8, 0), anchor="n"
                )
            else:
                rename_button.pack_forget()
            refresh_stats(owner)
            panel.pack(side="right", fill="y", before=canvas)
            redraw()

    def close_panel() -> None:
        nonlocal selected_tile
        selected_tile = None
        panel.pack_forget()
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
        human, computer = world.players
        if selected_tile is human.start:
            human = replace(human, resources=human.resources.increase(resource))
            world = replace(world, players=(human, computer))
            refresh_stats(human)

    def next_round() -> None:
        nonlocal world
        world = replace(world, round_number=world.round_number + 1)
        round_label.configure(text=f"Round {world.round_number}")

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

    tk.Button(header, text="Next round", command=next_round).pack(side="right")
    round_label.pack(side="right", padx=(0, 8))
    tk.Button(footer, text="Exit", command=on_exit).pack(side="right")
    tk.Button(footer, text="Save game", command=save_game).pack(
        side="right", padx=(0, 8)
    )
    title_row.pack(side="top", fill="x", padx=12, pady=(12, 4))
    panel_title.pack(side="left", fill="x", expand=True, anchor="n")
    panel_title.bind(
        "<Configure>", lambda event: panel_title.configure(wraplength=event.width)
    )
    rename_button = tk.Button(title_row, text="Rename", command=rename_capital)
    tk.Button(panel, text="Close", command=close_panel).pack(
        side="bottom", anchor="w", padx=12, pady=(4, 12)
    )
    refresh_stats = build_capital_stats(panel, increase_resource)
    canvas.pack(side="left", fill="both", expand=True)
    canvas.bind("<Configure>", redraw)
    canvas.bind("<Button-1>", select_tile)
