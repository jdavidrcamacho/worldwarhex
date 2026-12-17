import unittest
from math import sqrt

from world.maps.hexes import Tile
from world.maps.model import Player, WorldState
from world.maps.production import Production
from world.maps.unit_types import UNIT_TYPES
from world.maps.units import MapUnit


class UnitTypeTests(unittest.TestCase):
    def test_new_units_start_at_their_type_limits(self):
        for kind, spec in UNIT_TYPES.items():
            with self.subTest(kind=kind):
                unit = MapUnit(kind, 0)
                self.assertEqual(
                    (unit.health, unit.attack, unit.defence),
                    (spec.max_health, spec.max_attack, spec.max_defence),
                )
        artillery = MapUnit("artillery", 0, defence=15).queue_recovery("defence", 1)
        self.assertEqual(artillery.recover(1).defence, 20)

    def test_mixed_queue_reserves_type_specific_costs(self):
        queue = Production(
            pending=("infantry", "infantry", "artillery", "tank", "destroyer")
        )
        self.assertEqual(queue.available(3100, 105), (0, 0))

    def test_tank_moves_two_hexes_and_destroyer_cannot_land(self):
        tiles = [
            Tile(0, i * sqrt(3), terrain)
            for i, terrain in enumerate(("Land", "Land", "Land", "Sea"))
        ]
        players = (
            Player("Player", "human", "#d64545", tiles[0], "Home", "human"),
            Player("Computer", "computer", "#348ce0", tiles[2], "Enemy", "computer"),
        )
        world = WorldState(
            tiles, players, units=(MapUnit("tank", 0), MapUnit("destroyer", 3))
        )
        self.assertEqual(world.movement_tiles(tiles[0]), {1, 2})
        self.assertFalse(world.landing_tiles(tiles[3]))
        self.assertIs(world.land_fleet(tiles[3], 2), world)
        self.assertFalse(world.units[1].can_recover("defence", world.round_number))
