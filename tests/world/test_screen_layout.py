"""Desktop regressions for the minimap and narrow game window."""

import tkinter as tk
import unittest
from dataclasses import replace
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from tkinter import ttk
from unittest.mock import patch

from world.maps.generation import generate_world
from world.maps.player_setup import PlayerSetup
from world.maps.viewport import MapViewport
from world.save_file import load_world
from world.screens.game import show_game
from world.screens.minimap import Minimap
from world.screens.panel_resize import build_panel_body


class ScreenLayoutTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(f"Tk display unavailable: {error}")
        self.addCleanup(self.root.destroy)
        self.root.geometry("350x240")

    def test_orders_scroll_when_space_runs_out(self):
        panel = tk.Frame(self.root)
        panel.pack(fill="both", expand=True)
        body = build_panel_body(panel)
        view = body.master
        space = tk.Frame(body, height=300)
        space.pack()
        deploy = ttk.Button(body, text="Deploy")
        deploy.pack()
        self.root.update()
        self.assertLess(view.yview()[1], 1)
        view.yview_moveto(1)
        self.root.update()
        self.assertEqual(deploy.winfo_height(), deploy.winfo_reqheight())
        self.assertLessEqual(
            deploy.winfo_rooty() + deploy.winfo_height(),
            view.winfo_rooty() + view.winfo_height(),
        )
        space.pack_forget()
        self.root.update()
        self.assertEqual(view.yview(), (0, 1))

    def test_minimap_tracks_captured_capitals(self):
        world = generate_world(Random(42), size=(28, 18))
        first, second = world.players
        canvas = tk.Canvas(self.root)
        canvas.pack(fill="both", expand=True)
        mini = Minimap(canvas, world, MapViewport(world.tiles), lambda: None)
        mini.enabled = True
        self.root.update()
        mini.refresh(world)
        captured = world.with_province(
            second.start,
            replace(world.province_at(second.start), owner_id=first.player_id),
        )
        mini.refresh(captured)
        colors = [
            mini.canvas.itemcget(item, "fill")
            for item in mini.canvas.find_withtag("capital")
        ]
        self.assertEqual(colors, [first.color, first.color])

    def test_save_as_redirects_future_checkpoints_only_after_success(self):
        world = generate_world(
            Random(42),
            roster=(PlayerSetup("One", "Red"), PlayerSetup("Two", "Blue")),
            size=(28, 18),
        )

        def buttons(widget):
            for child in widget.winfo_children():
                if isinstance(child, ttk.Button):
                    yield child
                yield from buttons(child)

        with TemporaryDirectory() as folder:
            original = Path(folder) / "original.json"
            manual = Path(folder) / "copy.json"
            screen = tk.Frame(self.root)
            screen.pack()
            show_game(screen, world, self.root.destroy, original)
            controls = {button["text"]: button for button in buttons(screen)}
            with patch(
                "world.screens.game.filedialog.asksaveasfilename",
                return_value=str(manual),
            ):
                controls["Save game"].invoke()
            with (
                patch(
                    "world.screens.game.filedialog.asksaveasfilename",
                    return_value=str(original),
                ),
                patch("world.screens.game.save_world", side_effect=OSError),
                patch("world.screens.game.messagebox.showerror") as error,
            ):
                controls["Save game"].invoke()
                error.assert_called_once()
            controls["Next turn"].invoke()
            self.assertEqual(load_world(manual), world)
            self.assertEqual(
                load_world(manual.parent / "autosaves" / "copy.autosave.json"),
                world.next_turn(),
            )
            self.assertFalse(
                (manual.parent / "autosaves" / "original.autosave.json").exists()
            )
