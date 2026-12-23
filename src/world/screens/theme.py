"""Shared colors and Tkinter styling for World."""

import tkinter as tk
from importlib.resources import as_file, files
from tkinter import ttk

BACKGROUND = "#e8f4f3"
PANEL = "#f8fcfb"
INK = "#203d45"
MUTED = "#48656d"
ACCENT = "#176d68"


def configure_theme(root: tk.Tk) -> None:
    """Set up control styles with consistent colors across platforms."""
    style = ttk.Style(root)
    style.theme_use("clam")
    for name, background, hover, pressed in (
        ("Action.TButton", "#27645f", "#1e514d", "#153f3c"),
        ("Primary.Action.TButton", "#07504c", "#063e3b", "#042f2d"),
    ):
        style.configure(
            name,
            font=("TkDefaultFont", 10, "bold"),
            foreground="#ffffff",
            background=background,
            bordercolor=background,
            lightcolor=background,
            darkcolor=background,
            focuscolor="#ffffff",
            padding=(8, 5),
            relief="flat",
        )
        fills = [("disabled", "#e2e8e8"), ("pressed", pressed), ("active", hover)]
        style.map(
            name,
            foreground=[("disabled", "#526166")],
            background=fills,
            bordercolor=[("disabled", "#a9b5b6"), *fills[1:]],
            lightcolor=fills,
            darkcolor=fills,
        )
    style.configure("Compact.Action.TButton", padding=(8, 2))
    style.configure(
        "TCombobox",
        foreground=INK,
        fieldbackground=PANEL,
        background="#cce4e1",
        arrowcolor=INK,
        bordercolor="#739793",
        padding=(5, 3),
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", PANEL)],
        bordercolor=[("focus", ACCENT)],
    )


def action_button(
    parent: tk.Misc, *, primary: bool = False, compact: bool = False, **options
) -> ttk.Button:
    """Create a button that follows the shared action styles."""
    name = "Action.TButton"
    if primary:
        name = "Primary.Action.TButton"
    elif compact:
        name = "Compact.Action.TButton"
    return ttk.Button(parent, style=name, **options)


def load_banner(parent: tk.Misc, filename: str) -> tk.PhotoImage:
    """Load menu artwork from the installed game assets."""
    with as_file(files("world").joinpath("assets").joinpath(filename)) as path:
        return tk.PhotoImage(master=parent, file=str(path))


def menu_card(parent: tk.Misc, title: str, *, artwork: tk.PhotoImage) -> tk.Frame:
    """Create the menu surface with a small hex-map illustration."""
    card = tk.Frame(
        parent,
        bg=PANEL,
        padx=24,
        pady=20,
        highlightthickness=1,
        highlightbackground="#bdddd9",
    )
    image_label = tk.Label(card, image=artwork, bg=PANEL, borderwidth=0)
    image_label.image = artwork
    image_label.pack(pady=(0, 14))
    tk.Label(
        card, text=title, bg=PANEL, fg=INK, font=("TkDefaultFont", 26, "bold")
    ).pack(pady=(0, 14))
    return card


def responsive_menu(root: tk.Tk, title: str, filename: str) -> tk.Frame:
    """Scale artwork on visible menu cards only, keeping room for controls."""
    source = load_banner(root, filename)
    artwork = source.subsample(3, 3)
    card = menu_card(root, title, artwork=artwork)
    current = (1, 3)

    def resize(event: tk.Event) -> None:
        nonlocal current
        if event.widget not in (root, card) or not card.winfo_ismapped():
            return
        scale = min(
            root.winfo_width() * 0.75 / source.width(),
            root.winfo_height() * 0.5 / source.height(),
        )
        # Tk supports integer zoom and subsample factors.
        for zoom, sample in ((1, 1), (4, 5), (3, 4), (2, 3), (3, 5), (1, 2), (2, 5)):
            if zoom / sample <= scale:
                break
        else:
            zoom, sample = 1, max(3, round(1 / max(0.01, scale)))
        if current != (zoom, sample):
            original = source if zoom == 1 else source.zoom(zoom, zoom)
            artwork.tk.call(artwork, "copy", original, "-subsample", sample, "-shrink")
            current = (zoom, sample)

    card.bind("<Map>", resize)
    root.bind("<Configure>", resize, add="+")
    return card
