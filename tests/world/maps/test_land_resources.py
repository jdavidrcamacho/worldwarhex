import unittest
from random import Random
from unittest.mock import Mock

from world.capitals.resources import ENERGY_PER_FACTORY, CapitalResources
from world.maps.generation import generate_world
from world.maps.hexes import generate_land_resources


class LandResourceTests(unittest.TestCase):
    def test_only_ordinary_land_gets_random_tile_resources(self):
        for seed in range(10):
            with self.subTest(seed=seed):
                world = generate_world(Random(seed))
                for tile in world.tiles:
                    if tile.terrain == "Sea":
                        self.assertIsNone(world.resources_at(tile))
                        continue
                    if tile.structure is not None:
                        continue
                    stats = world.resources_at(tile)
                    self.assertIsNotNone(stats)
                    self.assertTrue(0 <= stats.manpower <= stats.food <= 1000)
                    self.assertTrue(0 <= stats.energy <= 1000)
                    self.assertTrue(0 <= stats.factories <= 10)
                    self.assertLessEqual(
                        stats.factories * ENERGY_PER_FACTORY, stats.energy
                    )
                self.assertTrue(
                    all(
                        world.resources_at(player.start) == CapitalResources()
                        for player in world.players
                    )
                )

    def test_generation_includes_both_range_endpoints(self):
        highest = Mock()
        highest.randint.side_effect = lambda low, high: high
        self.assertEqual(
            generate_land_resources(highest), CapitalResources(1000, 1000, 1000, 10)
        )
        lowest = Mock()
        lowest.randint.side_effect = lambda low, high: low
        self.assertEqual(generate_land_resources(lowest), CapitalResources(0, 0, 0, 0))
