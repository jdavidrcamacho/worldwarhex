"""Name and save a new world before opening the map."""

import re
import tkinter as tk
from pathlib import Path
from random import Random
from tkinter import messagebox, ttk
from typing import Callable

from ..maps.generation import generate_world
from ..maps.model import WorldState
from ..maps.terrain import ARCHIPELAGO, MAP_TYPES
from ..save_file import save_world
from .player_roster import build_player_roster
from .theme import INK, PANEL, action_button, menu_card


def new_save_path(folder: Path, name: str) -> Path:
    """Keep the supplied name as a single portable filename."""
    name = name.strip()
    if not name or name in (".", "..") or re.search(r'[<>:"/\\|?*\x00-\x1f]', name):
        raise ValueError(
            "Enter a world name without filename separators or special characters."
        )
    if re.fullmatch(
        r"CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9]", name.split(".")[0], re.IGNORECASE
    ):
        raise ValueError("Choose a different world name. This name is reserved.")
    return folder / f"{name}.json"


def show_new_game(
    root: tk.Tk,
    folder: Path,
    on_start: Callable[[WorldState, Path], None],
    on_back: Callable[[], None],
) -> None:
    """Show the form and open the map only after the first save succeeds."""
    form = menu_card(root, "Name your world")
    form.place(relx=0.5, rely=0.5, anchor="center")
    entry = tk.Entry(form, width=32, fg=INK, insertbackground=INK)
    entry.pack(fill="x", pady=(0, 10))
    map_options = tk.Frame(form, bg=PANEL)
    map_options.pack(fill="x", pady=(0, 12))
    tk.Label(map_options, text="Map type", bg=PANEL, fg=INK).pack(
        side="left", padx=(0, 8)
    )
    map_type = ttk.Combobox(map_options, values=MAP_TYPES, state="readonly", width=18)
    map_type.set(ARCHIPELAGO)
    map_type.pack(side="left", fill="x", expand=True)

    read_roster = build_player_roster(form)

    def start() -> None:
        """Validate the form, generate and save the world, then open the game."""
        try:
            path = new_save_path(folder, entry.get())
            roster, first_seat = read_roster()
            rng = Random()
            world = generate_world(
                rng,
                roster=roster,
                map_type=map_type.get(),
                first_seat=rng.randrange(len(roster))
                if first_seat is None
                else first_seat,
            )
            folder.mkdir(parents=True, exist_ok=True)
            save_world(path, world, overwrite=False)
        except FileExistsError:
            messagebox.showerror(
                "Could not start game",
                "That world name already has a save.",
                parent=root,
            )
        except (OSError, ValueError) as error:
            messagebox.showerror("Could not start game", str(error), parent=root)
        else:
            form.destroy()
            on_start(world, path)

    def back() -> None:
        """Close the setup form and return to the main menu."""
        form.destroy()
        on_back()

    action_button(form, text="Start Game", command=start, primary=True).pack(
        fill="x", pady=(0, 8)
    )
    action_button(form, text="Back", command=back).pack(fill="x")
    entry.bind("<Return>", lambda _event: start())
    entry.focus_set()
