"""Launch World War Hex and show the start menu."""

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

from . import GAME_NAME
from .maps.model import WorldState
from .save_file import load_world
from .screens.game import show_game
from .screens.new_game import show_new_game
from .screens.theme import (
    BACKGROUND,
    action_button,
    configure_theme,
    load_banner,
    menu_card,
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
    banner = load_banner(root, "main-menu.png")
    battle = load_banner(root, "skirmish.png")
    artwork = banner.subsample(3, 3)
    battle_art = battle.subsample(3, 3)
    menu = menu_card(root, GAME_NAME, artwork=artwork)
    skirmish = menu_card(root, "Skirmish", artwork=battle_art)

    current_scale = (1, 3)

    def resize_banner(event: tk.Event) -> None:
        """Scale both menus from the original image, leaving room for controls."""
        nonlocal current_scale
        if event.widget is not root:
            return

        scale = min(
            event.width * 0.6 / banner.width(), event.height * 0.45 / banner.height()
        )
        # Tk supports integer zoom and subsample factors. Only redraw at size changes.
        for zoom, sample in (
            (1, 1),
            (4, 5),
            (3, 4),
            (2, 3),
            (3, 5),
            (1, 2),
            (2, 5),
            (1, 3),
        ):
            if zoom / sample <= scale or (zoom, sample) == (1, 3):
                break
        if current_scale != (zoom, sample):
            # Zoom first so Tk samples the full detail of the original.
            for original, image in ((banner, artwork), (battle, battle_art)):
                source = original if zoom == 1 else original.zoom(zoom, zoom)
                image.tk.call(image, "copy", source, "-subsample", sample, "-shrink")
            current_scale = (zoom, sample)

    root.bind("<Configure>", resize_banner, add="+")

    def show_menu() -> None:
        """Center the start menu in the main window."""
        skirmish.place_forget()
        menu.place(relx=0.5, rely=0.5, anchor="center")

    def show_skirmish() -> None:
        """Show the options for starting or loading a skirmish."""
        menu.place_forget()
        skirmish.place(relx=0.5, rely=0.5, anchor="center")

    def start_game(world: WorldState, path: Path) -> None:
        """Open a world in its own frame and bind it to its save path."""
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

    action_button(menu, text="Skirmish", command=show_skirmish, primary=True).pack(
        fill="x", pady=(0, 8)
    )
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
