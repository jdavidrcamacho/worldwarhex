import unittest
from math import sqrt

from world.maps.combat import attacker_win_chance, resolve_exchange
from world.maps.hexes import Tile
from world.maps.model import Player, WorldState
from world.maps.units import MapUnit


class CombatTests(unittest.TestCase):
    def world(self, attacker, defender, *additional):
        terrain = "Land" if attacker.kind == "infantry" else "Sea"
        tiles = [Tile(0, i * sqrt(3), terrain) for i in range(5)]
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
        return WorldState(tiles, players, units=(attacker, defender, *additional))

    def test_equal_odds_and_underdog_upset(self):
        strongest = MapUnit("tank", 1, health=120, defence=60, controller="computer")
        weakest = MapUnit("tank", 0, health=60, attack=26, defence=60)
        self.assertAlmostEqual(
            attacker_win_chance(MapUnit("tank", 0, health=100, attack=88), strongest),
            0.5,
        )
        self.assertAlmostEqual(attacker_win_chance(weakest, strongest), 1 / 9)
        self.assertTrue(resolve_exchange(weakest, strongest, 0.10).attacker_won)
        self.assertFalse(resolve_exchange(weakest, strongest, 0.12).attacker_won)
