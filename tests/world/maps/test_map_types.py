import unittest
from random import Random

from world.maps.generation import generate_world
from world.maps.hexes import are_adjacent
from world.maps.player_setup import PLAYER_COLORS, PlayerSetup
from world.maps.terrain import ARCHIPELAGO, LAND_ONLY, MAP_TYPES, TWO_CONTINENTS


def land_components(tiles):
    remaining = {tile for tile in tiles if tile.terrain == "Land"}
    areas = []
    while remaining:
        area = {remaining.pop()}
        frontier = list(area)
        while frontier:
            tile = frontier.pop()
            neighbors = {other for other in remaining if are_adjacent(tile, other)}
            remaining.difference_update(neighbors)
            area.update(neighbors)
            frontier.extend(neighbors)
        areas.append(area)
    return areas


class MapTypeTests(unittest.TestCase):
    def test_map_types_have_room_for_five_capitals(self):
        roster = tuple(PlayerSetup(color, color) for color in tuple(PLAYER_COLORS)[:5])
        for map_type in MAP_TYPES:
            with self.subTest(map_type=map_type):
                world = generate_world(Random(42), roster=roster, map_type=map_type)
                self.assertEqual(len(world.tiles), 975)
                self.assertEqual(len({player.start for player in world.players}), 5)
                self.assertTrue(
                    all(player.start.terrain == "Land" for player in world.players)
                )
                if map_type == LAND_ONLY:
                    self.assertTrue(all(tile.terrain == "Land" for tile in world.tiles))

    def test_archipelago_has_many_small_islands_and_continents_has_two_large_ones(self):
        for seed in range(5):
            with self.subTest(seed=seed):
                islands = land_components(
                    generate_world(Random(seed), map_type=ARCHIPELAGO).tiles
                )
                self.assertTrue(9 <= len(islands) <= 12)
                self.assertLess(max(map(len, islands)), 30)
                continents = land_components(
                    generate_world(Random(seed), map_type=TWO_CONTINENTS).tiles
                )
                self.assertEqual(len(continents), 2)
                self.assertGreater(min(map(len, continents)), 100)

    def test_sea_layouts_vary_by_seed(self):
        for map_type in (ARCHIPELAGO, TWO_CONTINENTS):
            first = generate_world(Random(1), map_type=map_type)
            second = generate_world(Random(2), map_type=map_type)
            self.assertNotEqual(
                [tile.terrain for tile in first.tiles],
                [tile.terrain for tile in second.tiles],
            )
