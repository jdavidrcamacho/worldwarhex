"""Small independent spectator match behind the menu, and loading hints."""

import tkinter as tk
from random import Random, choice

from ..maps.canvas import draw_map
from ..maps.display import Display
from ..maps.generation import generate_world
from ..maps.player_setup import PlayerSetup
from .preferences import settings


def backdrop(root):
    canvas = tk.Canvas(root, bg="#183337", highlightthickness=0)
    root.tk.call("lower", canvas._w)
    world = None

    def tick():
        nonlocal world
        opts = settings(root)
        if canvas.winfo_ismapped() and opts.demo and opts.animations:
            if world is None or world.result or world.round_number > 45:
                roster = tuple(
                    PlayerSetup(c, c, "computer")
                    for c in ("Red", "Blue", "Green", "Orange")
                )
                world = generate_world(Random(), roster=roster, size=(28, 18))
            else:
                world = world.next_turn()
            draw_map(
                canvas,
                world,
                None,
                units=world.units,
                display=Display(names=False, grid=False, accessible=opts.accessible),
            )
            canvas.create_rectangle(
                0,
                0,
                canvas.winfo_width(),
                canvas.winfo_height(),
                fill="#112e32",
                outline="",
                stipple="gray50",
            )
        elif canvas.find_all():
            canvas.delete("all")
        root.after(2600, tick)

    root.after(200, tick)
    return canvas


def loading(root):
    hint = choice(
        (
            "Press N to cycle through available units.",
            "Scroll over the minimap to resize it.",
            "Use Supply view to plan repairs.",
            "Open Statistics to replay territory changes.",
        )
    )
    label = tk.Label(
        root,
        text="Preparing the map…\n" + hint,
        bg="#183337",
        fg="#fff2c2",
        padx=20,
        pady=20,
        font=("TkDefaultFont", 12, "bold"),
    )
    label.place(relx=0.5, rely=0.5, anchor="center")
    label.update_idletasks()
    return label
