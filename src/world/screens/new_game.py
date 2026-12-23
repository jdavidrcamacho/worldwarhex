"""Name and save a new world before opening the map."""

import re
import tkinter as tk
from pathlib import Path
from random import Random
from secrets import randbits
from tkinter import messagebox, ttk
from typing import Callable

from ..maps.canvas import draw_map
from ..maps.generation import generate_world
from ..maps.hexes import COLUMNS, MAP_SIZES, ROWS
from ..maps.model import WorldState
from ..maps.terrain import CUSTOM, MAP_TYPES, PANGAEA
from ..save_file import save_world
from .atmosphere import loading
from .player_roster import build_player_roster
from .theme import INK, PANEL, action_button, load_banner, menu_card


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
    form = menu_card(root, "Name your world", artwork=load_banner(root, "new-game.png"))
    form.place(relx=0.5, rely=0.5, anchor="center")
    entry = tk.Entry(form, width=32, fg=INK, insertbackground=INK)
    entry.pack(fill="x", pady=(0, 10))
    map_options = tk.Frame(form, bg=PANEL)
    map_options.pack(fill="x", pady=(0, 12))
    tk.Label(map_options, text="Map type", bg=PANEL, fg=INK).pack(
        side="left", padx=(0, 8)
    )
    map_type = ttk.Combobox(map_options, values=MAP_TYPES, state="readonly", width=18)
    map_type.set(PANGAEA)
    map_type.pack(side="left", fill="x", expand=True)
    tk.Label(map_options, text="Map size", bg=PANEL, fg=INK).pack(
        side="left", padx=(12, 8)
    )
    sizes = {f"{columns} × {rows}": (columns, rows) for columns, rows in MAP_SIZES}
    map_size = ttk.Combobox(map_options, values=tuple(sizes), state="readonly", width=9)
    map_size.set(f"{COLUMNS} × {ROWS}")
    map_size.pack(side="left")

    percent = tk.StringVar(value="50")
    custom = tk.Frame(map_options, bg=PANEL)
    tk.Label(custom, text="Land %", fg=INK, bg=PANEL).pack(side="left")
    ttk.Spinbox(custom, from_=5, to=100, width=3, textvariable=percent).pack(
        side="left"
    )

    def change_layout(_event=None):
        if map_type.get() == CUSTOM:
            custom.pack(side="left")
        else:
            custom.pack_forget()

    map_type.bind("<<ComboboxSelected>>", change_layout)
    seed_row = tk.Frame(form, bg=PANEL)
    seed_row.pack(fill="x", pady=(0, 8))
    tk.Label(seed_row, text="Map seed", bg=PANEL, fg=INK).pack(side="left")
    seed = tk.StringVar(value=str(randbits(32)))
    ttk.Entry(seed_row, textvariable=seed, width=15).pack(side="left", padx=8)
    action_button(
        seed_row,
        text="New seed",
        compact=True,
        command=lambda: seed.set(str(randbits(32))),
    ).pack(side="left")
    read_roster = build_player_roster(form)

    def build_world() -> WorldState:
        """Use identical settings for the preview and the initial save."""
        roster = read_roster()
        value = seed.get().strip()
        if not value:
            value = str(randbits(32))
            seed.set(value)
        if not value.isascii() or not value.isdecimal() or len(value) > 20:
            raise ValueError("Enter a map seed of up to 20 digits.")
        number = int(value)
        if map_type.get() == CUSTOM and not percent.get().isdecimal():
            raise ValueError("Enter a whole land percentage from 5 to 100.")
        return generate_world(
            Random(number),
            roster=roster,
            map_type=map_type.get(),
            land_percent=int(percent.get()) if map_type.get() == CUSTOM else 50,
            size=sizes[map_size.get()],
            first_seat=Random(number).randrange(len(roster)),
        )

    def preview() -> None:
        try:
            world = build_world()
        except ValueError as error:
            messagebox.showerror("Could not preview map", str(error), parent=root)
            return
        dialog = tk.Toplevel(root, bg=PANEL)
        dialog.title(f"{map_type.get()} · {map_size.get()} · Seed {seed.get()}")
        dialog.transient(root)
        dialog.bind("<Escape>", lambda _event: dialog.destroy())
        action_button(dialog, text="Back to setup", command=dialog.destroy).pack(
            side="bottom", pady=8
        )
        canvas = tk.Canvas(
            dialog,
            width=min(860, root.winfo_width() - 32),
            height=min(560, root.winfo_height() - 100),
            bg=PANEL,
            highlightthickness=0,
        )
        canvas.pack(fill="both", expand=True)
        canvas.bind("<Configure>", lambda _event: draw_map(canvas, world, None))
        dialog.grab_set()

    action_button(seed_row, text="Preview map", compact=True, command=preview).pack(
        side="right"
    )

    def start() -> None:
        """Validate the form, generate and save the world, then open the game."""
        hint = loading(root)
        try:
            path = new_save_path(folder, entry.get())
            world = build_world()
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
        finally:
            hint.destroy()

    def back() -> None:
        """Close the setup form and return to the skirmish menu."""
        form.destroy()
        on_back()

    actions = tk.Frame(form, bg=PANEL)
    actions.pack(fill="x")
    action_button(actions, text="Back", command=back).pack(side="left", padx=(0, 8))
    action_button(actions, text="Start Game", command=start, primary=True).pack(
        fill="x"
    )
    entry.bind("<Return>", lambda _event: start())
    entry.focus_set()
