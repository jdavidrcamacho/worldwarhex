"""Launch World War Hex and show the start menu."""

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

from . import GAME_NAME
from .maps.model import WorldState
from .save_file import load_world
from .screens.atmosphere import backdrop, loading
from .screens.game import show_game
from .screens.new_game import show_new_game
from .screens.preferences import apply_theme, preferences
from .screens.theme import (
    BACKGROUND,
    action_button,
    configure_theme,
    responsive_menu,
)


def main() -> None:
    """Open the start menu and run the Tk event loop."""
    root = tk.Tk()
    root.title(GAME_NAME)
    root.geometry("1000x720")
    root.minsize(630, 540)
    root.configure(bg=BACKGROUND)
    configure_theme(root)

    save_folder = Path.cwd() / "saves"
    menu = responsive_menu(root, GAME_NAME, "main-menu.png")
    background = backdrop(root)
    version = tk.Label(root, text="v1.3.1", bg="#183337", fg="white", padx=8, pady=3)
    skirmish = responsive_menu(root, "Skirmish", "skirmish.png")

    def show_menu() -> None:
        """Center the start menu in the main window."""
        skirmish.place_forget()
        background.place(relwidth=1, relheight=1)
        version.place(relx=1, rely=1, anchor="se")
        menu.place(relx=0.5, rely=0.5, anchor="center")

    def show_skirmish() -> None:
        """Show the options for starting or loading a skirmish."""
        version.place_forget()
        menu.place_forget()
        skirmish.place(relx=0.5, rely=0.5, anchor="center")

    def start_game(world: WorldState, path: Path) -> None:
        """Open a world in its own frame and bind it to its save path."""
        background.place_forget()
        screen = tk.Frame(root, bg=BACKGROUND)

        def exit_game() -> None:
            """Destroy the game frame and return to the start menu."""
            screen.destroy()
            show_menu()

        skirmish.place_forget()
        show_game(screen, world, exit_game, path)
        screen.pack(fill="both", expand=True)

    def new_game() -> None:
        """Replace the skirmish menu with the new-world form."""
        skirmish.place_forget()
        show_new_game(root, save_folder, start_game, show_skirmish)
        apply_theme(root)

    def load_game() -> None:
        """Prompt for a save and open it only if loading succeeds."""
        filename = filedialog.askopenfilename(
            parent=root,
            title="Load Game",
            filetypes=[(f"{GAME_NAME} save", "*.json")],
            initialdir=save_folder if save_folder.is_dir() else save_folder.parent,
        )
        if filename:
            hint = loading(root)
            try:
                world = load_world(Path(filename))
            except (OSError, ValueError) as error:
                messagebox.showerror("Could not load game", str(error), parent=root)
            else:
                start_game(world, Path(filename))
            finally:
                hint.destroy()

    action_button(menu, text="Skirmish", command=show_skirmish, primary=True).pack(
        fill="x", pady=(0, 8)
    )
    action_button(
        menu, text="Settings", command=lambda: preferences(root, show_menu)
    ).pack(fill="x", pady=(0, 8))
    action_button(menu, text="Exit", command=root.destroy).pack(fill="x")

    action_button(skirmish, text="New Game", command=new_game, primary=True).pack(
        fill="x", pady=(0, 8)
    )
    action_button(skirmish, text="Load Game", command=load_game).pack(
        fill="x", pady=(0, 8)
    )
    action_button(skirmish, text="Back", command=show_menu).pack(fill="x")

    show_menu()
    root.mainloop()


if __name__ == "__main__":
    main()
