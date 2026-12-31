"""Desktop regressions for the minimap and narrow game window."""

import tkinter as tk
import unittest
from dataclasses import replace
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from tkinter import ttk
from unittest.mock import patch

from world.maps.canvas import draw_map
from world.maps.generation import generate_world
from world.maps.player_setup import PlayerSetup
from world.maps.units import MapUnit
from world.maps.viewport import MapViewport
from world.save_file import load_world
from world.screens.computer_turn import ComputerTurn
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

    def test_six_players_preview_and_reserve_colors(self):
        from world.maps.player_setup import PLAYER_COLORS
        from world.maps.unit_markers import marker_ink
        from world.screens.new_game import show_new_game
        from world.screens.theme import configure_theme

        def widgets(parent):
            for widget in parent.winfo_children():
                yield widget
                yield from widgets(widget)

        configure_theme(self.root)
        self.root.geometry("630x540")
        show_new_game(self.root, Path("."), lambda *_: None, lambda: None)
        self.root.update()
        buttons = {
            w["text"]: w for w in widgets(self.root) if isinstance(w, ttk.Button)
        }
        for _ in range(4):
            buttons["Add player"].invoke()
        self.root.update()
        boxes = [
            w
            for w in widgets(self.root)
            if isinstance(w, ttk.Combobox) and w.get() in PLAYER_COLORS
        ]
        self.assertEqual(len(boxes), 6)
        self.assertEqual(len(set(PLAYER_COLORS.values())), 16)
        boxes[0].set("Charcoal")
        boxes[0].event_generate("<<ComboboxSelected>>")
        self.root.update()
        for box in boxes:
            self.assertEqual(len(box["values"]), 11)
            self.assertEqual(set(box["values"]) & {b.get() for b in boxes}, {box.get()})
            badge = box.master.grid_slaves(row=box.grid_info()["row"], column=0)[0]
            self.assertEqual(badge["bg"], PLAYER_COLORS[box.get()])
            self.assertEqual(badge["fg"], marker_ink(badge["bg"]))
            for widget in (badge, box):
                self.assertTrue(widget.winfo_viewable())
                self.assertGreaterEqual(widget.winfo_rootx(), self.root.winfo_rootx())
                self.assertLessEqual(
                    widget.winfo_rootx() + widget.winfo_width(),
                    self.root.winfo_rootx() + 630,
                )
                self.assertLessEqual(
                    widget.winfo_rooty() + widget.winfo_height(),
                    self.root.winfo_rooty() + 540,
                )
        released = boxes[-1].get()
        buttons["Remove last"].invoke()
        self.assertIn(released, boxes[0]["values"])

    def test_speed_cycles_and_all_views_fit_the_minimum_window(self):
        from world.screens.preferences import settings
        from world.screens.theme import configure_theme

        configure_theme(self.root)
        self.root.geometry("630x540")
        settings(self.root).scale = 110
        screen = tk.Frame(self.root)
        screen.pack(fill="both", expand=True)
        world = generate_world(Random(42), size=(28, 18))
        with TemporaryDirectory() as folder:
            show_game(screen, world, self.root.destroy, Path(folder) / "test.json")
            self.root.update()

            def widgets(parent):
                for child in parent.winfo_children():
                    yield child
                    yield from widgets(child)

            speed = next(
                w
                for w in widgets(screen)
                if isinstance(w, ttk.Button) and w["text"] == "AI 1×"
            )
            for n in (2, 4, 1):
                speed.invoke()
                self.assertEqual(speed["text"], f"AI {n}×")
                self.assertEqual(settings(screen).speed, n)
            mode = next(
                w
                for w in widgets(screen)
                if isinstance(w, ttk.Combobox) and w.winfo_ismapped()
            )
            bulk = [
                w
                for w in widgets(screen)
                if isinstance(w, ttk.Button) and w["text"].endswith(" all units")
            ]
            self.assertEqual(len(bulk), 3)
            for button in bulk:
                self.assertTrue(button.winfo_ismapped())
                self.assertGreater(button.winfo_rooty(), mode.winfo_rooty())
            # Reserve extra selector space to exercise wrapping even at low DPI.
            mode.configure(width=21)
            for name in mode["values"]:
                mode.set(name)
                mode.event_generate("<<ComboboxSelected>>")
                self.root.update()
                self.assertEqual(settings(screen).mode, name)
                for w in widgets(screen):
                    if isinstance(w, (ttk.Button, tk.Label)) and w.winfo_ismapped():
                        self.assertGreaterEqual(
                            w.winfo_width(), w.winfo_reqwidth(), w["text"]
                        )
                        self.assertGreaterEqual(
                            w.winfo_height(), w.winfo_reqheight(), w["text"]
                        )

    def test_bulk_recovery_preserves_other_orders_and_ownership(self):
        world = generate_world(Random(42), size=(28, 18))
        player = world.active_player
        home = world.graph.index(player.start)
        other = next(p for p in world.players if p != player)
        tiles = iter(world.graph.neighbors[home])
        unit = MapUnit("infantry", home, controller=player.player_id, defence=0)
        units = (
            unit,
            replace(unit, tile_index=next(tiles)),
            replace(unit, tile_index=next(tiles), last_moved_round=world.round_number),
            replace(unit, tile_index=next(tiles), recovery=("defence",)),
            replace(
                unit,
                tile_index=world.graph.index(other.start),
                controller=other.player_id,
            ),
        )
        self.root.geometry("1100x600")
        for label, stat in (
            ("Entrench", "defence"),
            ("Resupply", "attack"),
            ("Repair", "health"),
        ):
            with (
                self.subTest(label=label),
                patch("world.screens.game.draw_map", return_value={}) as draw,
            ):
                screen = tk.Frame(self.root)
                screen.pack(fill="both", expand=True)
                damaged = tuple(replace(u, **{stat: 1}) for u in units)
                show_game(
                    screen,
                    replace(world, units=damaged),
                    self.root.destroy,
                    Path("unused.json"),
                )
                self.root.update()
                mode = next(
                    w
                    for frame in screen.winfo_children()
                    for w in frame.winfo_children()
                    if isinstance(w, ttk.Combobox)
                )
                button = next(
                    w
                    for frame in mode.master.winfo_children()
                    for w in frame.winfo_children()
                    if isinstance(w, ttk.Button) and w["text"] == f"{label} all units"
                )
                self.assertTrue(button.winfo_ismapped())
                self.assertEqual(button.master.grid_info()["row"], 0)
                button.invoke()
                expected = tuple(replace(u, recovery=(stat,)) for u in damaged[:2])
                self.assertEqual(draw.call_args.args[1].units, expected + damaged[2:])
                self.assertTrue(button.instate(["disabled"]))
                screen.destroy()

    def test_idle_units_do_not_block_turn_and_buttons_have_no_hover_text(self):
        world = generate_world(
            Random(42),
            roster=(PlayerSetup("One", "Red"), PlayerSetup("Two", "Blue")),
            size=(28, 18),
        )
        player = world.active_player
        unit = MapUnit(
            "infantry", world.graph.index(player.start), controller=player.player_id
        )
        world = replace(world, units=(unit,))
        self.assertTrue(world.idle_units())
        screen = tk.Frame(self.root)
        screen.pack()
        with (
            TemporaryDirectory() as folder,
            patch(
                "world.screens.game.messagebox.askyesno", return_value=False
            ) as prompt,
            patch("world.screens.game.autosave") as save,
        ):
            show_game(screen, world, self.root.destroy, Path(folder) / "game.json")
            self.root.update()

            def buttons(parent):
                for child in parent.winfo_children():
                    if isinstance(child, ttk.Button):
                        yield child
                    yield from buttons(child)

            controls = {b["text"]: b for b in buttons(screen)}
            for button in controls.values():
                self.assertFalse(button.bind("<Enter>"))
            controls["Next turn"].invoke()
            prompt.assert_not_called()
            self.assertEqual(save.call_args.args[1], world.next_turn())

    def test_playback_reuses_terrain_while_panning_and_updating_claims(self):
        world = generate_world(Random(42), map_type="Land", size=(28, 18))
        player = world.active_player
        home = world.graph.index(player.start)
        target = world.graph.neighbors[home][0]
        unit = MapUnit("infantry", target, controller=player.player_id)
        world = replace(world, units=(unit,))
        claimed = world.conquer(world.tiles[target])
        playback = ComputerTurn()
        playback.action(world, player.player_id, None, None, None)
        playback.play(self.root, lambda step: None, lambda: None)
        playback._cancel()
        self.root.update_idletasks()
        canvas = playback.canvas
        playback._draw_step(world, (6, 10, 10))
        terrain = canvas.find_withtag("terrain")
        self.assertEqual(len(terrain), len(world.tiles))
        start = canvas.coords(terrain[home])
        canvas.addtag_withtag("moving", "map-unit")
        canvas.create_line(0, 0, 1, 1, tags="capture")

        playback._draw_step(claimed, (6, 17, 7))
        self.assertEqual(canvas.find_withtag("terrain"), terrain)
        self.assertEqual(canvas.coords(terrain[home])[:2], [start[0] + 7, start[1] - 3])
        self.assertFalse(canvas.find_withtag("moving"))
        self.assertFalse(canvas.find_withtag("capture"))
        layers = canvas.find_all()
        stripes = canvas.find_withtag("pending-conquest")
        self.assertTrue(stripes)
        self.assertLess(
            layers.index(stripes[-1]),
            layers.index(canvas.find_withtag("territory-border")[0]),
        )

        second = world.graph.neighbors[home][1]
        both = replace(
            claimed, units=(*claimed.units, replace(unit, tile_index=second))
        )
        playback._draw_step(both.conquer(world.tiles[second]), (6, 17, 7))
        self.assertEqual(canvas.find_withtag("terrain"), terrain)
        self.assertEqual(len(canvas.find_withtag("pending-conquest")), 2 * len(stripes))
        playback._draw_step(world, (6, 17, 7))
        self.assertFalse(canvas.find_withtag("pending-conquest"))

        resolved = claimed.next_round()
        playback._draw_step(resolved, (6, 17, 7))
        captured = canvas.find_withtag("terrain")
        self.assertNotEqual(captured, terrain)
        playback._draw_step(resolved, (7, 17, 7))
        self.assertNotEqual(canvas.find_withtag("terrain"), captured)
        playback.finish()

    def test_sandbags_follow_remaining_land_defence(self):
        world = generate_world(Random(42), size=(28, 18))
        player = world.active_player
        home = world.graph.index(player.start)
        canvas = tk.Canvas(self.root)
        canvas.pack()
        self.root.update()
        for kind, defence, expected in (
            ("infantry", 1, True),
            ("tank", 60, True),
            ("artillery", 0, False),
            ("destroyer", 80, False),
        ):
            with self.subTest(kind=kind, defence=defence):
                unit = MapUnit(kind, home, controller=player.player_id, defence=defence)
                draw_map(canvas, world, None, units=(unit,))
                self.assertEqual(bool(canvas.find_withtag("sandbags")), expected)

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
