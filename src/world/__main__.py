"""Launch World War Hex and show the start menu."""

import tkinter as tk
from importlib.resources import as_file, files
from pathlib import Path
from tkinter import filedialog, messagebox

from . import GAME_NAME
from .maps.model import WorldState
from .save_file import load_world
from .screens.game import show_game
from .screens.new_game import show_new_game
from .screens.theme import BACKGROUND, action_button, configure_theme, menu_card


def main() -> None:
    """Open the start menu and run the Tk event loop."""
    root = tk.Tk()
    root.title(GAME_NAME)
    root.geometry("1000x720")
    root.minsize(630, 540)
    root.configure(bg=BACKGROUND)
    configure_theme(root)

    save_folder = Path.cwd() / "saves"
    banner_resource = files("world").joinpath("assets").joinpath("world-war-hex.png")
    with as_file(banner_resource) as banner_path:
        artwork = tk.PhotoImage(master=root, file=str(banner_path)).subsample(3, 3)
    menu = menu_card(root, GAME_NAME, artwork=artwork)

    def show_menu() -> None:
        """Center the start menu in the main window."""
        menu.place(relx=0.5, rely=0.5, anchor="center")

    show_menu()

    def start_game(world: WorldState, path: Path) -> None:
        """Open a world in its own frame and bind it to its save path."""
        screen = tk.Frame(root, bg=BACKGROUND)

        def exit_game() -> None:
            """Destroy the game frame and return to the start menu."""
            screen.destroy()
            show_menu()

        menu.place_forget()
        show_game(screen, world, exit_game, path)
        screen.pack(fill="both", expand=True)

    def new_game() -> None:
        """Replace the start menu with the new-world form."""
        menu.place_forget()
        show_new_game(root, save_folder, start_game, show_menu)

    def load_game() -> None:
        """Prompt for a save and open it only if loading succeeds."""
        filename = filedialog.askopenfilename(
            parent=root,
            title="Load Game",
            filetypes=[(f"{GAME_NAME} save", "*.json")],
            initialdir=save_folder if save_folder.is_dir() else save_folder.parent,
        )
        if filename:
            try:
                world = load_world(Path(filename))
            except (OSError, ValueError) as error:
                messagebox.showerror("Could not load game", str(error), parent=root)
            else:
                start_game(world, Path(filename))

    action_button(menu, text="New game", command=new_game, primary=True).pack(
        fill="x", pady=(0, 8)
    )
    action_button(menu, text="Load Game", command=load_game).pack(fill="x", pady=(0, 8))
    action_button(menu, text="Exit", command=root.destroy).pack(fill="x")
    root.mainloop()


if __name__ == "__main__":
    main()
