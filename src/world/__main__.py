"""Launch World and show the start menu."""

from pathlib import Path
from random import Random
import tkinter as tk
from tkinter import filedialog, messagebox

from .game_screen import show_game
from .map_model import WorldState, generate_world
from .save_file import load_world


def main() -> None:
    """Open the start menu and run the Tk event loop."""
    root = tk.Tk()
    root.title("World")
    root.geometry("1000x720")
    root.minsize(630, 400)
    root.configure(bg="#16262e")

    menu = tk.Frame(root, bg="#16262e")
    menu.place(relx=0.5, rely=0.5, anchor="center")
    tk.Label(menu, text="World", bg="#16262e", fg="#edf4ee",
             font=("TkDefaultFont", 32, "bold")).pack(pady=(0, 24))

    def start_game(world: WorldState) -> None:
        screen = tk.Frame(root, bg="#16262e")

        def exit_game() -> None:
            screen.destroy()
            menu.place(relx=0.5, rely=0.5, anchor="center")

        menu.place_forget()
        show_game(screen, world, exit_game)
        screen.pack(fill="both", expand=True)

    def load_game() -> None:
        filename = filedialog.askopenfilename(
            parent=root, title="Load Game", filetypes=[("World save", "*.json")],
        )
        if filename:
            try:
                world = load_world(Path(filename))
            except (OSError, ValueError) as error:
                messagebox.showerror("Could not load game", str(error), parent=root)
            else:
                start_game(world)

    tk.Button(menu, text="New game", command=lambda: start_game(generate_world(Random()))).pack(
        fill="x", pady=(0, 8)
    )
    tk.Button(menu, text="Load Game", command=load_game).pack(fill="x", pady=(0, 8))
    tk.Button(menu, text="Exit", command=root.destroy).pack(fill="x")
    root.mainloop()


if __name__ == "__main__":
    main()
