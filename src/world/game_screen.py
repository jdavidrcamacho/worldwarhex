"""Build the in-game screen and handle hex selection."""

from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox
from typing import Callable

from .map_canvas import LAND, draw_map
from .map_model import WorldState
from .save_file import save_world


def show_game(screen: tk.Frame, world: WorldState, on_exit: Callable[[], None]) -> None:
    """Populate the game screen with a map and its controls."""
    header = tk.Frame(screen, bg="#16262e")
    header.pack(fill="x", padx=24, pady=(16, 8))
    tk.Label(header, text="World", bg="#16262e", fg="#edf4ee",
             font=("TkDefaultFont", 24, "bold")).pack(side="left")
    map_area = tk.Frame(screen, bg="#16262e")
    map_area.pack(fill="both", expand=True)
    canvas = tk.Canvas(map_area, bg="#16262e", highlightthickness=0)
    panel = tk.Frame(map_area, bg="#213741", width=200)
    panel.pack_propagate(False)
    structure_label = tk.Label(panel, bg="#213741", fg="#edf4ee", anchor="w")

    tiles, players = world
    selected_tile = None
    tile_items = {}

    def redraw(_event=None) -> None:
        nonlocal tile_items
        tile_items = draw_map(canvas, tiles, players, selected_tile)

    def select_tile(event: tk.Event) -> None:
        nonlocal selected_tile
        items = canvas.find_overlapping(event.x, event.y, event.x, event.y)
        if items:
            selected_tile = tile_items[items[-1]]
            structure_label.configure(text=selected_tile.structure or "")
            panel.pack(side="right", fill="y", before=canvas)
            redraw()

    def close_panel() -> None:
        nonlocal selected_tile
        selected_tile = None
        panel.pack_forget()
        redraw()

    def save_game() -> None:
        filename = filedialog.asksaveasfilename(
            parent=screen, title="Save game", initialfile="world.json",
            defaultextension=".json", filetypes=[("World save", "*.json")],
        )
        if filename:
            try:
                save_world(Path(filename), world)
            except OSError as error:
                messagebox.showerror("Could not save game", str(error), parent=screen)

    tk.Button(header, text="Exit", command=on_exit).pack(side="right")
    tk.Button(header, text="Save game", command=save_game).pack(side="right", padx=(0, 8))
    tk.Label(panel, text="Hex details", bg="#213741", fg="#edf4ee").pack(
        side="top", anchor="w", padx=12, pady=(12, 4)
    )
    tk.Button(panel, text="Close", command=close_panel).pack(side="top", anchor="w", padx=12)
    structure_label.pack(fill="x", padx=12, pady=(16, 0))
    canvas.pack(side="left", fill="both", expand=True)
    canvas.bind("<Configure>", redraw)
    canvas.bind("<Button-1>", select_tile)

    legend = tk.Frame(screen, bg="#16262e")
    legend.pack(pady=(4, 16))
    for label, color in [("Land", LAND), ("Sea", "#79b7d9"), ("Coast · half land / half sea", "#d5e0dc"),
                         *((f"{player.name[0]} · {player.name} capital", player.color)
                           for player in players)]:
        tk.Label(legend, text=label, bg="#16262e", fg=color, padx=8).pack(side="left")
