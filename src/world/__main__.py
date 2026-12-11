"""Launch World and show the start menu."""

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

from .maps.model import WorldState
from .save_file import load_world
from .screens.game import show_game
from .screens.new_game import show_new_game


def main() -> None:
    """Open the start menu and run the Tk event loop."""
    root = tk.Tk()
    root.title("World")
    root.geometry("1000x720")
    root.minsize(630, 400)
    root.configure(bg="#16262e")

    save_folder = Path.cwd() / "saves"
    menu = tk.Frame(root, bg="#16262e")

    def show_menu() -> None:
        menu.place(relx=0.5, rely=0.5, anchor="center")

    show_menu()
    tk.Label(
        menu,
        text="World",
        bg="#16262e",
        fg="#edf4ee",
        font=("TkDefaultFont", 32, "bold"),
    ).pack(pady=(0, 24))

    def start_game(world: WorldState, path: Path) -> None:
        screen = tk.Frame(root, bg="#16262e")

        def exit_game() -> None:
            screen.destroy()
            show_menu()

        menu.place_forget()
        show_game(screen, world, exit_game, path)
        screen.pack(fill="both", expand=True)

    def new_game() -> None:
        menu.place_forget()
        show_new_game(root, save_folder, start_game, show_menu)

    def load_game() -> None:
        filename = filedialog.askopenfilename(
            parent=root,
            title="Load Game",
            filetypes=[("World save", "*.json")],
            initialdir=save_folder if save_folder.is_dir() else save_folder.parent,
        )
        if filename:
            try:
                world = load_world(Path(filename))
            except (OSError, ValueError) as error:
                messagebox.showerror("Could not load game", str(error), parent=root)
            else:
                start_game(world, Path(filename))

    tk.Button(menu, text="New game", command=new_game).pack(fill="x", pady=(0, 8))
    tk.Button(menu, text="Load Game", command=load_game).pack(fill="x", pady=(0, 8))
    tk.Button(menu, text="Exit", command=root.destroy).pack(fill="x")
    root.mainloop()


if __name__ == "__main__":
    main()
