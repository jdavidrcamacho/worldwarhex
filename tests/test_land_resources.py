import unittest
from random import Random

from world.capitals.resources import ENERGY_PER_FACTORY, CapitalResources
from world.maps.generation import generate_world


class LandResourceTests(unittest.TestCase):
    def test_only_ordinary_land_gets_random_tile_resources(self):
        for seed in range(10):
            with self.subTest(seed=seed):
                world = generate_world(Random(seed))
                for tile in world.tiles:
                    if tile.terrain == "Sea" or tile.structure is not None:
                        self.assertIsNone(tile.resources)
                        continue
                    stats = tile.resources
                    self.assertIsNotNone(stats)
                    self.assertTrue(0 <= stats.manpower <= stats.food <= 100)
                    self.assertTrue(0 <= stats.energy <= 500)
                    self.assertTrue(0 <= stats.factories <= 5)
                    self.assertLessEqual(
                        stats.factories * ENERGY_PER_FACTORY, stats.energy
                    )
                self.assertTrue(
                    all(
                        player.resources == CapitalResources()
                        for player in world.players
                    )
                )
