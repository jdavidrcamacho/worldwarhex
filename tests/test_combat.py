import unittest
from dataclasses import replace
from math import sqrt

from world.maps.combat import attacker_win_chance, resolve_exchange
from world.maps.hexes import Tile
from world.maps.model import Player, WorldState
from world.maps.units import MapUnit


class CombatTests(unittest.TestCase):
    def world(self, attacker, defender, *additional):
        terrain = "Land" if attacker.kind == "division" else "Sea"
        tiles = [Tile(0, i * sqrt(3), terrain) for i in range(5)]
        players = (
            Player("Player", "human", "#d64545", Tile(-3, 0, "Land"), "Home"),
            Player("Computer", "computer", "#348ce0", Tile(3, 0, "Land"), "Enemy"),
        )
        return WorldState(tiles, players, units=(attacker, defender, *additional))

    def test_equal_odds_and_underdog_upset(self):
        strongest = MapUnit("division", 1, controller="computer")
        weakest = MapUnit("division", 0, health=50, attack=50, defence=50)
        self.assertAlmostEqual(
            attacker_win_chance(MapUnit("division", 0), strongest), 0.5
        )
        self.assertAlmostEqual(attacker_win_chance(weakest, strongest), 1 / 9)
        self.assertTrue(resolve_exchange(weakest, strongest, 0.10).attacker_won)
        self.assertFalse(resolve_exchange(weakest, strongest, 0.12).attacker_won)

    def test_survivors_stay_in_place_and_only_attacker_spends_action(self):
        world = self.world(
            MapUnit("division", 0), MapUnit("division", 1, controller="computer")
        )
        origin = world.tiles[0]
        self.assertEqual(world.attack_tiles(origin), {1})
        updated, exchange = world.attack(origin, 1, 0.25)
        self.assertTrue(exchange.attacker_won)
        self.assertEqual(
            [(unit.tile_index, unit.health) for unit in updated.units],
            [(0, 90), (1, 65)],
        )
        self.assertFalse(updated.movement_tiles(origin))
        self.assertFalse(updated.can_conquer(origin))
        self.assertTrue(updated.units[1].can_move(updated.round_number))
        self.assertEqual(updated.attack(origin, 1, 0), (updated, None))
        lost, exchange = world.attack(origin, 1, 0.75)
        self.assertFalse(exchange.attacker_won)
        self.assertEqual([unit.health for unit in lost.units], [65, 90])

    def test_winning_attacker_advances_only_if_defender_is_destroyed(self):
        attacker = MapUnit("division", 0)
        defender = MapUnit("division", 1, health=35, controller="computer")
        world = self.world(attacker, defender)
        updated, _ = world.attack(world.tiles[0], 1, 0)
        self.assertEqual(
            updated.units,
            (
                replace(
                    attacker,
                    tile_index=1,
                    health=90,
                    last_moved_round=1,
                    used_actions=("attack",),
                ),
            ),
        )
        self.assertEqual(updated.player_unit_count, 1)
        world = self.world(replace(attacker, health=10), defender)
        self.assertFalse(world.attack(world.tiles[0], 1, 0)[0].units)

    def test_fleet_can_attack_at_range_three_with_a_clear_sea_path(self):
        attacker = MapUnit("fleet", 0)
        defender = MapUnit("fleet", 3, controller="computer")
        world = self.world(attacker, defender)
        self.assertEqual(world.attack_tiles(world.tiles[0]), {3})
        blocked = self.world(attacker, defender, MapUnit("fleet", 2))
        self.assertFalse(blocked.attack_tiles(blocked.tiles[0]))
        inland = world.tiles.copy()
        inland[1] = replace(inland[1], terrain="Land")
        blocked = replace(world, tiles=inland)
        self.assertFalse(blocked.attack_tiles(blocked.tiles[0]))
        distant = self.world(attacker, replace(defender, tile_index=4))
        self.assertFalse(distant.attack_tiles(distant.tiles[0]))
