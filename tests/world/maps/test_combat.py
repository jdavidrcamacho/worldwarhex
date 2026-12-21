import unittest
from dataclasses import replace
from math import sqrt

from world.maps.combat import attacker_win_chance, resolve_exchange, territory_penalty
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

    def test_territory_affects_each_units_active_combat_stat(self):
        attacker = MapUnit("infantry", 0)
        defender = MapUnit("infantry", 1, controller="computer")
        world = self.world(attacker, defender)
        source, target = world.tiles[:2]
        neutral = attacker_win_chance(attacker, replace(defender, defence=95))
        for owner, attack in ((None, 48.75), ("computer", 47.5), ("human", 50)):
            world = world.with_province(
                source, replace(world.provinces[0], owner_id=owner)
            )
            expected = attacker_win_chance(
                replace(attacker, attack=attack), replace(defender, defence=95)
            )
            self.assertEqual(
                attacker_win_chance(attacker, defender, world=world), expected
            )
            if owner != "human":
                _, exchange = world.attack(source, 1, (expected + neutral) / 2)
                self.assertFalse(exchange.attacker_won)
        world = world.with_province(
            target, replace(world.provinces[1], owner_id="computer")
        )
        self.assertEqual(
            attacker_win_chance(attacker, defender, world=world),
            attacker_win_chance(attacker, defender),
        )
        world = world.with_province(
            target, replace(world.provinces[1], owner_id="human")
        )
        self.assertEqual(territory_penalty(world, defender), 10)
        invaded = attacker_win_chance(attacker, defender, world=world)
        self.assertEqual(
            invaded, attacker_win_chance(attacker, replace(defender, defence=90))
        )
        _, exchange = world.attack(source, 1, (neutral + invaded) / 2)
        self.assertTrue(exchange.attacker_won)
        ship = MapUnit("destroyer", 0)
        self.assertEqual(
            territory_penalty(self.world(ship, MapUnit("transport", 1)), ship), 0
        )

    def test_tank_attack_uses_target_terrain_and_preserves_cover(self):
        tank = MapUnit("tank", 0)
        enemy = MapUnit("infantry", 1, controller="computer")
        for feature, attack, cover in (
            (None, 110, 0),
            ("Hills", 95, 5),
            ("Forest", 90, 10),
            ("Mountain", 80, 20),
            ("River", 85, 15),
        ):
            with self.subTest(feature=feature):
                target = Tile(0, sqrt(3), "Land", feature=feature)
                expected = attacker_win_chance(
                    replace(tank, attack=attack), replace(enemy, defence=100 + cover)
                )
                self.assertAlmostEqual(
                    attacker_win_chance(tank, enemy, target), expected
                )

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
