import unittest
from random import Random
from unittest.mock import Mock

from world.maps.canvas import LAND, LAND_SHADES, SEA, SHALLOWS, SHELF, blend, draw_map
from world.maps.generation import generate_world
from world.maps.player_setup import PLAYER_COLORS, PlayerSetup


class PlayerSetupTests(unittest.TestCase):
    def test_default_names_and_distinct_colors(self):
        human, computer = generate_world(Random(42)).players
        self.assertEqual((human.name, computer.name), ("Player 1", "Player 2"))
        self.assertNotEqual(human.color, computer.color)
        self.assertNotIn(LAND, PLAYER_COLORS.values())
        self.assertNotIn(SEA, PLAYER_COLORS.values())

    def test_controlled_terrain_is_tinted_with_player_colors(self):
        world = generate_world(
            Random(42), PlayerSetup("Ada", "Violet"), PlayerSetup("Turing", "Orange")
        )
        human, computer = world.players
        self.assertEqual((human.name, computer.name), ("Ada", "Turing"))
        canvas = Mock()
        canvas.winfo_width.return_value = 1000
        canvas.winfo_height.return_value = 600
        canvas.bbox.return_value = (10, 10, 80, 24)
        canvas.create_polygon.side_effect = range(2 * len(world.tiles))
        canvas.create_line.side_effect = range(
            2 * len(world.tiles), 8 * len(world.tiles)
        )
        items = draw_map(canvas, world, None)

        for item, call in enumerate(canvas.create_polygon.call_args_list):
            if call.kwargs.get("tags") != ("terrain",):
                continue
            tile = items[item]
            fill = call.kwargs["fill"]
            owner = next((p for p in world.players if p.start is tile), None)
            if owner:
                palette = {blend(shade, owner.color, 0.38) for shade in LAND_SHADES}
            else:
                palette = (
                    LAND_SHADES if tile.terrain == "Land" else (SEA, SHELF, SHALLOWS)
                )
            self.assertIn(fill, palette)

    def test_both_players_cannot_select_the_same_color(self):
        with self.assertRaisesRegex(ValueError, "different colors"):
            generate_world(
                Random(42), PlayerSetup("Ada", "Red"), PlayerSetup("Turing", "Red")
            )
