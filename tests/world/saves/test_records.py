import unittest
from dataclasses import asdict
from math import sqrt

from world.maps.hexes import Tile
from world.maps.units import MapUnit
from world.saves.records import load_production, load_units


class SaveRecordTests(unittest.TestCase):
    def test_retired_unit_types_and_actions_are_rejected(self):
        tiles = [Tile(0, 0, "Land"), Tile(0, sqrt(3), "Sea")]
        for kind in ("division", "fleet"):
            with self.subTest(kind=kind):
                unit = asdict(MapUnit("infantry", 0))
                unit["kind"] = kind
                with self.assertRaisesRegex(ValueError, "invalid unit type"):
                    load_units([unit], tiles, 1, {"human"})
                with self.assertRaisesRegex(ValueError, "invalid production"):
                    load_production(
                        {"pending": [kind], "ready": [], "deployed": []}, version=8
                    )
        unit = asdict(MapUnit("infantry", 0))
        unit.update(recovery=[], used_actions=["deploy"])
        with self.assertRaisesRegex(ValueError, "invalid unit actions"):
            load_units([unit], tiles, 1, {"human"})
