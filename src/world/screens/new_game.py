"""Name and save a new world before opening the map."""

import re
import tkinter as tk
from pathlib import Path
from random import Random
from tkinter import messagebox, ttk
from typing import Callable

from ..maps.generation import generate_world
from ..maps.model import WorldState
from ..maps.player_setup import (
    DEFAULT_COMPUTER,
    DEFAULT_PLAYER,
    PLAYER_COLORS,
    PlayerSetup,
)
from ..save_file import save_world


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
    form = tk.Frame(root, bg="#16262e")
    form.place(relx=0.5, rely=0.5, anchor="center")
    tk.Label(form, text="Name your world", bg="#16262e", fg="#edf4ee").pack(
        pady=(0, 12)
    )
    entry = tk.Entry(form, width=32)
    entry.pack(fill="x", pady=(0, 16))

    players = tk.Frame(form, bg="#16262e")
    players.pack(fill="x", pady=(0, 16))
    tk.Label(players, text="Name", bg="#16262e", fg="#edf4ee").grid(
        row=0, column=1, sticky="w"
    )
    tk.Label(players, text="Color", bg="#16262e", fg="#edf4ee").grid(
        row=0, column=2, sticky="w"
    )
    controls = []
    for row, (label, defaults) in enumerate(
        (("You", DEFAULT_PLAYER), ("Computer", DEFAULT_COMPUTER)), start=1
    ):
        tk.Label(players, text=label, bg="#16262e", fg="#edf4ee").grid(
            row=row, column=0, sticky="w", padx=(0, 8), pady=4
        )
        name = tk.Entry(players, width=22)
        name.insert(0, defaults.name)
        name.grid(row=row, column=1, padx=(0, 8))
        color = ttk.Combobox(
            players, values=tuple(PLAYER_COLORS), state="readonly", width=9
        )
        color.set(defaults.color)
        color.grid(row=row, column=2)
        controls.append((name, color))

    def start() -> None:
        try:
            path = new_save_path(folder, entry.get())
            human, computer = (
                PlayerSetup(name.get(), color.get()) for name, color in controls
            )
            world = generate_world(Random(), human, computer)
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
        form.destroy()
        on_back()

    tk.Button(form, text="Start Game", command=start).pack(fill="x", pady=(0, 8))
    tk.Button(form, text="Back", command=back).pack(fill="x")
    entry.bind("<Return>", lambda _event: start())
    entry.focus_set()
