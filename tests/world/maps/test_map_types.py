import unittest
from itertools import combinations
from random import Random

from world.maps.generation import generate_world
from world.maps.hexes import MAP_SIZES, are_adjacent
from world.maps.player_setup import PLAYER_COLORS, PlayerSetup
from world.maps.terrain import (
    ARCHIPELAGO,
    BOTTLENECK,
    CUSTOM,
    FJORDS,
    FOUR_CONTINENTS,
    INLAND_SEA,
    LAKES,
    LAND_ONLY,
    MAP_TYPES,
    PANGAEA,
    RANDOM,
    RING,
    THREE_CONTINENTS,
    TWO_CONTINENTS,
)


def terrain_components(tiles, terrain="Land"):
    remaining = {tile for tile in tiles if tile.terrain == terrain}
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
    def test_graph_indexes_final_terrain_and_capitals(self):
        world = generate_world(Random(42), map_type=LAND_ONLY, size=(28, 18))
        self.assertEqual(
            world.graph.indices, {tile: i for i, tile in enumerate(world.tiles)}
        )

    def test_random_rolls_each_hex_independently(self):
        world = generate_world(Random(42), map_type=RANDOM)
        rng = Random(42)
        self.assertEqual(
            [tile.terrain for tile in world.tiles],
            ["Land" if rng.random() < 0.5 else "Sea" for _ in world.tiles],
        )

    def test_map_types_have_room_for_six_capitals(self):
        roster = tuple(PlayerSetup(color, color) for color in tuple(PLAYER_COLORS)[:6])
        for map_type in MAP_TYPES:
            with self.subTest(map_type=map_type):
                world = generate_world(Random(42), roster=roster, map_type=map_type)
                self.assertEqual(len(world.tiles), 975)
                self.assertEqual(len({player.start for player in world.players}), 6)
                self.assertTrue(
                    all(player.start.terrain == "Land" for player in world.players)
                )
                if map_type == LAND_ONLY:
                    self.assertTrue(all(tile.terrain == "Land" for tile in world.tiles))

    def test_map_sizes_have_requested_dimensions_and_starting_positions(self):
        roster = tuple(PlayerSetup(color, color) for color in tuple(PLAYER_COLORS)[:6])
        for size in MAP_SIZES:
            for map_type in MAP_TYPES:
                with self.subTest(size=size, map_type=map_type):
                    world = generate_world(
                        Random(42), roster=roster, size=size, map_type=map_type
                    )
                    columns, rows = size
                    self.assertEqual(len(world.tiles), columns * rows)
                    self.assertEqual(len({tile.x for tile in world.tiles}), columns)
                    self.assertEqual(len({tile.y for tile in world.tiles[:rows]}), rows)
                    starts = {player.start for player in world.players}
                    self.assertEqual(len(starts), len(roster))
                    self.assertTrue(all(tile.terrain == "Land" for tile in starts))
                    for tile in starts:
                        index = world.graph.index(tile)
                        self.assertGreaterEqual(
                            len(world.graph.reachable(index, 1, "Land")), 2
                        )
                        self.assertFalse(
                            any(
                                world.tiles[i] in starts
                                for i in world.graph.reachable(index, 4)
                            )
                        )

    def test_bottleneck_has_one_crossing_between_connected_halves(self):
        columns, rows = size = MAP_SIZES[0]
        for seed in (0, 5, 42):
            tiles = generate_world(Random(seed), map_type=BOTTLENECK, size=size).tiles
            waist = [
                t
                for i, t in enumerate(tiles)
                if i // rows == columns // 2 and t.terrain == "Land"
            ]
            self.assertEqual(len(waist), 1)
            self.assertEqual(len(terrain_components(tiles)), 1)
            self.assertEqual(
                len(terrain_components([t for t in tiles if t not in waist])), 2
            )

    def test_fjords_reach_inland_without_splitting_the_mainland(self):
        columns, rows = size = MAP_SIZES[0]
        for seed in (5, 11, 42):
            tiles = generate_world(Random(seed), map_type=FJORDS, size=size).tiles
            self.assertEqual(len(terrain_components(tiles)), 1)
            self.assertEqual(len(terrain_components(tiles, "Sea")), 1)
            for edge in (range(rows // 2), range(rows // 2, rows)):
                inlets = [
                    x
                    for x in range(1, columns - 1)
                    if all(tiles[x * rows + y].terrain == "Sea" for y in edge)
                ]
                self.assertGreaterEqual(len(inlets), 2)

    def test_ring_and_lakes_have_enclosed_water(self):
        columns, rows = size = MAP_SIZES[0]
        for map_type, edge in ((RING, "Sea"), (LAKES, "Land")):
            tiles = generate_world(Random(42), map_type=map_type, size=size).tiles
            self.assertEqual(len(terrain_components(tiles)), 1)
            for i, tile in enumerate(tiles):
                if i // rows in (0, columns - 1) or i % rows in (0, rows - 1):
                    self.assertEqual(tile.terrain, edge)
            water = terrain_components(tiles, "Sea")
            if map_type == RING:
                self.assertEqual(len(water), 2)
                self.assertEqual(tiles[columns // 2 * rows + rows // 2].terrain, "Sea")
            else:
                self.assertGreaterEqual(len(water), 3)

    def test_three_continents_have_no_stray_islands(self):
        for seed in (2, 3, 42, 54):
            tiles = generate_world(
                Random(seed), map_type=THREE_CONTINENTS, size=MAP_SIZES[0]
            ).tiles
            continents = terrain_components(tiles)
            self.assertEqual(len(continents), 3)
            self.assertGreater(min(map(len, continents)), len(tiles) // 10)
            self.assertEqual(len(terrain_components(tiles, "Sea")), 1)

    def test_four_continents_have_no_stray_islands(self):
        for seed in (0, 3, 11, 16, 19):
            world = generate_world(
                Random(seed), map_type=FOUR_CONTINENTS, size=(28, 18)
            )
            self.assertEqual(len(terrain_components(world.tiles)), 4)

    def test_custom_percentage(self):
        roster = tuple(PlayerSetup(c, c) for c in list(PLAYER_COLORS)[:5])
        for percent in (5, 27, 100):
            world = generate_world(
                Random(123),
                map_type=CUSTOM,
                size=(28, 18),
                roster=roster,
                land_percent=percent,
            )
            self.assertEqual(
                sum(t.terrain == "Land" for t in world.tiles),
                round(504 * percent / 100),
            )
        with self.assertRaises(ValueError):
            generate_world(Random(0), map_type=CUSTOM, land_percent=101)

    def test_skirmish_map_choices_in_alphabetical_order(self):
        self.assertEqual(
            MAP_TYPES,
            (
                "Archipelago",
                "Asymmetrical",
                "Bottleneck",
                "Custom",
                "Fjords",
                "Four continents",
                "Inland sea",
                "Lakes",
                "Land",
                "Mediterranean",
                "Pangaea",
                "Random",
                "Ring",
                "Three continents",
                "Two continents",
            ),
        )

    def test_small_continents_stay_separated(self):
        for size in ((28, 18), (20, 20)):
            with self.subTest(size=size):
                world = generate_world(Random(0), size=size, map_type=TWO_CONTINENTS)
                self.assertEqual(len(terrain_components(world.tiles)), 2)

    def test_capitals_vary_across_seeds_and_stay_well_spaced(self):
        roster = tuple(PlayerSetup(color, color) for color in tuple(PLAYER_COLORS)[:5])
        second_seat_sites = set()
        for seed in range(12):
            world = generate_world(Random(seed), roster=roster, map_type=LAND_ONLY)
            starts = [player.start for player in world.players]
            second_seat_sites.add(starts[1])
            for first, second in combinations(starts, 2):
                distance_squared = (first.x - second.x) ** 2 + (first.y - second.y) ** 2
                self.assertGreaterEqual(distance_squared, 5**2 * 3)
        self.assertGreater(len(second_seat_sites), 4)

    def test_pangaea_and_inland_sea_form_connected_land_and_water(self):
        columns, rows = size = MAP_SIZES[0]
        for map_type, edge in ((PANGAEA, "Sea"), (INLAND_SEA, "Land")):
            for seed in range(5):
                with self.subTest(map_type=map_type, seed=seed):
                    world = generate_world(Random(seed), size=size, map_type=map_type)
                    border = [
                        tile
                        for index, tile in enumerate(world.tiles)
                        if index // rows in (0, columns - 1)
                        or index % rows in (0, rows - 1)
                    ]
                    self.assertTrue(all(tile.terrain == edge for tile in border))
                    self.assertEqual(len(terrain_components(world.tiles)), 1)
                    self.assertEqual(len(terrain_components(world.tiles, "Sea")), 1)

    def test_archipelago_has_many_small_islands_and_continents_has_two_large_ones(self):
        for seed in range(5):
            with self.subTest(seed=seed):
                islands = terrain_components(
                    generate_world(Random(seed), map_type=ARCHIPELAGO).tiles
                )
                self.assertTrue(9 <= len(islands) <= 12)
                self.assertLess(max(map(len, islands)), 30)
                continents = terrain_components(
                    generate_world(Random(seed), map_type=TWO_CONTINENTS).tiles
                )
                self.assertEqual(len(continents), 2)
                self.assertGreater(min(map(len, continents)), 100)

    def test_sea_layouts_vary_by_seed(self):
        for map_type in (
            ARCHIPELAGO,
            TWO_CONTINENTS,
            PANGAEA,
            INLAND_SEA,
            RANDOM,
            BOTTLENECK,
            FJORDS,
            LAKES,
            RING,
            THREE_CONTINENTS,
        ):
            first = generate_world(Random(1), map_type=map_type)
            second = generate_world(Random(2), map_type=map_type)
            self.assertNotEqual(
                [tile.terrain for tile in first.tiles],
                [tile.terrain for tile in second.tiles],
            )
