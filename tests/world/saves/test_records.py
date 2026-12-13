import unittest
from dataclasses import replace
from math import sqrt

from world.maps.hexes import Tile
from world.maps.units import MapUnit
from world.saves.records import load_production, load_units


class SaveRecordTests(unittest.TestCase):
    def test_legacy_units_and_orders_load_with_new_types(self):
        tiles = [Tile(0, 0, "Land"), Tile(0, sqrt(3), "Sea")]
        units = load_units(
            [
                {"kind": "division", "tile_index": 0, "attack": 95},
                {"kind": "fleet", "tile_index": 1, "health": 64, "defence": 90},
            ],
            tiles,
            1,
            {"human"},
        )
        self.assertEqual(units[0], MapUnit("infantry", 0))
        self.assertEqual(units[1], replace(MapUnit("transport", 1), health=64))
        queue = load_production({"pending": ["fleet"], "ready": ["division"]})
        self.assertEqual(queue.pending, ("transport",))
        self.assertEqual(queue.advance().ready, ("infantry", "transport"))
