"""Check in-match comparisons against actual orders and round transitions."""

import unittest
from dataclasses import replace
from math import sqrt

from world.capitals.resources import CapitalResources
from world.maps.hexes import Tile
from world.maps.model import Player, WorldState
from world.maps.units import MapUnit
from world.rules.victory import resolve_eliminations
from world.screens.results import statistics_tables


def rows(world):
    return {title: data for title, _, data in statistics_tables(world)}


class StatisticsTests(unittest.TestCase):
    def setUp(self):
        tiles = [Tile(0, i * sqrt(3), "Land") for i in range(5)]
        players = (
            Player("Ada", "human", "#d64545", tiles[0], "Home", "human"),
            Player("Lin", "computer", "#348ce0", tiles[4], "Base", "computer"),
        )
        self.world = WorldState(tiles, players)
        self.home = tiles[0]

    def test_orders_reserve_capacity_and_become_completed_units(self):
        world = self.world.with_province(
            self.world.tiles[1],
            replace(
                self.world.provinces[1],
                owner_id="human",
                resources=CapitalResources(300, 600, 800, 4),
            ),
        )
        queued = world.produce(self.home, "infantry")
        current = rows(queued)
        self.assertEqual(current["Production"][0][1:], (1, 0, "1/2", 1))
        self.assertEqual(current["Overview"][0][5], 0)
        self.assertEqual(current["Resources"][0][1:], ("300", "1,600", "1,800", "4"))
        self.assertEqual(current["Resources"][1][1:], ("1,000", "1,000", "1,000", "10"))
        completed = rows(queued.next_round())
        self.assertEqual(completed["Overview"][0][5], 1)
        self.assertEqual(completed["Production"][0][1:], (0, 1, "1/2", 1))
        self.assertEqual(completed["Capacity used"][0][1:], ("1,000", "10"))

    def test_available_units_and_losses_follow_each_seat(self):
        world = replace(
            self.world,
            units=(
                MapUnit("infantry", 1, last_moved_round=1),
                MapUnit("infantry", 3, controller="computer"),
            ),
        )
        current = rows(world)
        self.assertEqual(current["Overview"][0][0], "1 · Ada (Human)")
        self.assertEqual(current["Overview"][0][4], len(world.idle_units()))
        self.assertEqual(
            current["Overview"][1][:5], ("2 · Lin (AI)", "Active", 1, 1, 1)
        )
        self.assertEqual(current["Forces"][1][1:], (1, 0, 100, 50, 100))
        final = rows(resolve_eliminations(world, {"computer"}))
        self.assertEqual(final["Overview"][1][1:], ("Eliminated", 0, 0, 0, 0, 0, 1))
        self.assertEqual(final["Overview"][0][1], "Winner")
