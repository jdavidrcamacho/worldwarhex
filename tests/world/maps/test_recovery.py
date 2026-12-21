"""Supply, passive recovery, movement costs and explicit recovery orders."""

import unittest
from dataclasses import replace
from math import sqrt

from world.maps.hexes import Tile
from world.maps.model import Player, WorldState
from world.maps.units import MapUnit, Supply


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        tiles = [Tile(0, i * sqrt(3), "Land") for i in range(5)]
        player = Player("Red", "human", "#d64545", tiles[0], "Home", "red")
        world = WorldState(tiles, (player,))
        self.world = world.with_province(
            tiles[1], replace(world.provinces[1], owner_id="red")
        )
        self.unit = MapUnit(
            "tank", 0, controller="red", health=60, attack=40, defence=20
        )

    def test_supply_and_preview_match_resolution(self):
        for index, level, repair, resupply in (
            (0, Supply.CAPITAL, 30, 40),
            (1, Supply.FRIENDLY, 20, 30),
            (2, Supply.ADJACENT, 10, 20),
            (3, Supply.ISOLATED, 0, 0),
        ):
            unit = replace(self.unit, tile_index=index)
            self.assertIs(self.world.supply_level(unit), level)
            for stat, gain in (("health", repair), ("attack", resupply)):
                self.assertEqual(self.world.can_recover(unit, stat), bool(gain))
                self.assertEqual(unit.recovery_amount(stat, level), gain)
                ordered = unit.queue_recovery(stat, 1)
                result = replace(self.world, units=(ordered,)).next_round()
                self.assertEqual(
                    result.units[0], replace(unit, **{stat: getattr(unit, stat) + gain})
                )

    def test_supply_is_rechecked_after_conquest(self):
        unit = replace(self.unit, tile_index=2).queue_recovery("attack", 1)
        invader = MapUnit("infantry", 1, controller="blue")
        blue = Player(
            "Blue", "computer", "#348ce0", self.world.tiles[4], "Base", "blue"
        )
        world = replace(
            self.world, players=(*self.world.players, blue), units=(unit, invader)
        )
        self.assertTrue(world.supplied(unit))
        after = world.conquer(world.tiles[1]).next_round()
        self.assertFalse(after.supplied(unit))
        self.assertEqual(after.units[0].attack, 40)
        self.assertFalse(after.units[0].recovery)

    def test_idle_rest_needs_supply_except_for_defence(self):
        rested = replace(self.world, units=(self.unit,)).next_round().units[0]
        self.assertEqual(rested, replace(self.unit, health=65, attack=45, defence=25))
        isolated = replace(self.unit, tile_index=4)
        self.assertEqual(
            replace(self.world, units=(isolated,)).next_round().units[0],
            replace(isolated, defence=25),
        )
        capped = replace(self.unit, health=119, attack=99, defence=59)
        self.assertEqual(capped.recover(1), MapUnit("tank", 0, controller="red"))
        for spent in (
            replace(self.unit, last_moved_round=1),
            replace(self.unit, deployed_round=1),
            self.unit.use_action("attack", 1),
            self.unit.use_action("conquer", 1),
        ):
            self.assertEqual(spent.recover(1), replace(spent, used_actions=()))

    def test_stationary_ships_do_not_stack_defence(self):
        ship = MapUnit("destroyer", 0, defence=10, health=80, attack=40)
        self.assertEqual(
            ship.recover(1), replace(ship, defence=20, health=85, attack=45)
        )
        self.assertEqual(
            ship.use_action("attack", 1).recover(1), replace(ship, defence=20)
        )

    def test_entrenchment_is_unit_specific_and_capped(self):
        for kind, first, second in (
            ("infantry", 20, 50),
            ("tank", 10, 25),
            ("artillery", 10, 20),
        ):
            unit = MapUnit(kind, 0, defence=0)
            for number, expected in enumerate((first, second), 1):
                gain = unit.recovery_amount("defence", Supply.ISOLATED)
                self.assertEqual(unit.defence + gain, expected)
                unit = unit.queue_recovery("defence", number).recover(
                    number, supplied=False
                )
                self.assertEqual(unit.defence, expected)

    def test_movement_costs_half_of_maximum_defence(self):
        for kind, cost in (
            ("infantry", 50),
            ("tank", 30),
            ("artillery", 10),
            ("transport", 15),
            ("destroyer", 40),
        ):
            unit = MapUnit(kind, 0)
            tiles = [Tile(0, y, unit.spec.terrain) for y in (0, sqrt(3))]
            for defence in (unit.defence, cost + 1, 1):
                world = WorldState(tiles, (), units=(replace(unit, defence=defence),))
                moved = world.move(tiles[0], 1).units[0]
                self.assertEqual(moved.defence, max(0, defence - cost))
