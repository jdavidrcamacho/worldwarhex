import unittest
from dataclasses import replace
from math import sqrt

from world.maps.hexes import Tile
from world.maps.model import Player, WorldState
from world.maps.units import MapUnit


class FleetLandingTests(unittest.TestCase):
    def setUp(self):
        self.sea, self.coast, self.water, self.inland = [
            Tile(0, row * sqrt(3), terrain)
            for row, terrain in ((0, "Sea"), (1, "Land"), (-1, "Sea"), (2, "Land"))
        ]
        players = (
            Player("Player", "human", "#d64545", Tile(-3, 0, "Land"), "Home", "human"),
            Player(
                "Computer",
                "computer",
                "#348ce0",
                Tile(3, 0, "Land"),
                "Enemy",
                "computer",
            ),
        )
        self.fleet = MapUnit(
            "transport", 0, name="Expedition", health=80, attack=5, defence=20
        )
        self.world = WorldState(
            [self.sea, self.coast, self.water, self.inland],
            players,
            units=(self.fleet,),
        )

    def test_landing_converts_the_fleet_and_uses_its_round_action(self):
        self.assertEqual(self.world.landing_tiles(self.sea), {1})
        self.assertIs(self.world.land_fleet(self.sea, 2), self.world)
        self.assertIs(self.world.land_fleet(self.sea, 3), self.world)
        landed = self.world.land_fleet(self.sea, 1)
        self.assertIsNone(landed.unit_at(self.sea))
        self.assertIsNone(landed.owner(self.coast))
        self.assertEqual(landed.player_unit_count, 1)
        self.assertEqual(
            landed.units,
            (
                replace(
                    self.fleet,
                    kind="infantry",
                    tile_index=1,
                    last_moved_round=1,
                    attack=45,
                    defence=90,
                ),
            ),
        )
        self.assertFalse(landed.movement_tiles(self.coast))
        self.assertFalse(landed.can_conquer(self.coast))
        self.assertFalse(landed.units[0].can_use_action("attack", 1))
        self.assertTrue(landed.next_round().can_conquer(self.coast))

    def test_landing_is_blocked_by_occupancy_or_an_order_already_used(self):
        occupied = replace(self.world, units=(self.fleet, MapUnit("infantry", 1)))
        self.assertFalse(occupied.landing_tiles(self.sea))
        attacked = self.world.update_unit(self.fleet.use_action("attack", 1))
        self.assertFalse(attacked.landing_tiles(self.sea))
        moved = self.world.move(self.sea, 2)
        self.assertFalse(moved.units[0].can_use_action("deploy", 1))
        self.assertFalse(moved.landing_tiles(self.water))
