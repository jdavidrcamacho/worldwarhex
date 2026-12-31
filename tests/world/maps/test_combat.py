import unittest
from dataclasses import replace
from math import sqrt

from world.maps.combat import (
    attacker_win_chance,
    preview_exchange,
    resolve_exchange,
    territory_penalty,
)
from world.maps.hexes import Tile
from world.maps.model import Player, WorldState
from world.maps.units import MapUnit
from world.screens.combat_preview import combat_prompt


class CombatTests(unittest.TestCase):
    def world(self, attacker, defender, *additional):
        terrain = attacker.spec.terrain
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
            ("Hills", 95, 10),
            ("Forest", 85, 20),
            ("Mountain", 70, 30),
            ("River", 80, 15),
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

    def test_infantry_attack_and_unit_specific_cover(self):
        for feature, modifier, bonuses in (
            (None, 0, (0, 0, 0)),
            ("Hills", 5, (10, 5, 5)),
            ("Forest", 10, (20, 5, 10)),
            ("River", -10, (15, 5, 10)),
            ("Mountain", 15, (30, 5, 15)),
        ):
            target = Tile(0, sqrt(3), "Land", feature=feature)
            for kind, bonus in zip(("infantry", "tank", "artillery"), bonuses):
                defender = MapUnit(kind, 1, controller="computer")
                preview = preview_exchange(MapUnit("infantry", 0), defender, target)
                self.assertAlmostEqual(preview.attack, 50 * (100 + modifier) / 100)
                self.assertEqual(preview.defence, defender.defence + bonus)
                self.assertEqual(
                    preview_exchange(MapUnit("artillery", 0), defender, target).attack,
                    90,
                )

    def test_flanking_applies_after_territory_and_cover(self):
        attacker = MapUnit("tank", 1)
        defender = MapUnit("infantry", 0, controller="computer")
        tiles = [Tile(0, 0, "Land", feature="Mountain")]
        tiles.extend(
            Tile(x, y, "Land")
            for x, y in (
                (0, sqrt(3)),
                (0, -sqrt(3)),
                (1.5, sqrt(3) / 2),
                (1.5, -sqrt(3) / 2),
                (-1.5, sqrt(3) / 2),
                (-1.5, -sqrt(3) / 2),
            )
        )
        players = self.world(attacker, defender).players
        for n, penalty in enumerate((0, 5, 10, 15, 20, 30), 1):
            units = (
                defender,
                attacker,
                *(
                    MapUnit("infantry", i, controller="human" if i <= n else "computer")
                    for i in range(2, 7)
                ),
            )
            world = WorldState(tiles, players, units=units)
            preview = preview_exchange(attacker, defender, world=world)
            self.assertEqual(preview.adjacent_enemies, n)
            self.assertAlmostEqual(preview.defence, (95 + 30) * (100 - penalty) / 100)
            self.assertAlmostEqual(preview.attack, 68.25)
            prompt = combat_prompt(world, attacker, defender)
            self.assertIn(f"{preview.chance:.1%}", prompt)
            self.assertIn(f"Defence 100 → {preview.defence:.2f}", prompt)
            for roll, won in ((preview.chance - 1e-6, True), (preview.chance, False)):
                _, exchange = world.attack(tiles[1], 0, roll)
                self.assertEqual(exchange.attacker_won, won)

    def test_direct_damage_spans_both_ranges_and_caps_at_remaining_health(self):
        attacker = MapUnit("infantry", 0)
        defender = MapUnit("tank", 1, controller="computer")
        chance = attacker_win_chance(attacker, defender)
        for low, high, won in ((0, chance, True), (chance, 1, False)):
            pairs = set()
            for i in range(121):
                roll = low + (high - low) * (i + 0.5) / 121
                exchange = resolve_exchange(attacker, defender, roll)
                self.assertEqual(exchange.attacker_won, won)
                pair = exchange.attacker_damage, exchange.defender_damage
                pairs.add(pair if won else pair[::-1])
            self.assertEqual(
                pairs, {(a, b) for a in range(5, 16) for b in range(30, 41)}
            )
        exchange = resolve_exchange(
            replace(attacker, health=2), replace(defender, health=3), 0
        )
        self.assertEqual((exchange.attacker_damage, exchange.defender_damage), (2, 3))

    def test_indirect_fire_is_not_an_adjacent_flanker(self):
        attacker = MapUnit("artillery", 0)
        defender = MapUnit("infantry", 2, controller="computer")
        world = self.world(attacker, defender, MapUnit("infantry", 1))
        preview = preview_exchange(attacker, defender, world=world)
        self.assertEqual(preview.adjacent_enemies, 1)
        self.assertIn("No retaliation", combat_prompt(world, attacker, defender))
        for roll, damage in ((0, 20), (1, 5)):
            updated, exchange = world.attack(world.tiles[0], 2, roll)
            self.assertEqual(
                (exchange.attacker_damage, exchange.defender_damage), (0, damage)
            )
            self.assertEqual(updated.units[0].attack, 70)

    def test_coastal_fire_crosses_occupied_hexes_and_uses_one_decision(self):
        for kind, enemy in (("artillery", "transport"), ("destroyer", "tank")):
            attacker = MapUnit(kind, 0)
            defender = MapUnit(enemy, 2, controller="computer")
            tiles = [
                Tile(
                    0,
                    i * sqrt(3),
                    attacker.spec.terrain if i == 0 else defender.spec.terrain,
                )
                for i in range(4)
            ]
            units = (
                attacker,
                replace(defender, tile_index=1),
                defender,
                replace(defender, tile_index=3),
            )
            world = WorldState(
                tiles, self.world(attacker, defender).players, units=units
            )
            self.assertEqual(world.attack_tiles(tiles[0]), {1, 2})
            for target in (1, 2):
                fired, exchange = world.attack(tiles[0], target, 0)
                self.assertTrue(exchange.indirect)
                self.assertEqual(
                    (exchange.attacker_damage, exchange.defender_damage), (0, 20)
                )
                self.assertEqual(fired.units[0].attack, attacker.attack - 20)
                self.assertFalse(fired.attack_tiles(tiles[0]))
                self.assertFalse(fired.movement_tiles(tiles[0]))
            friendly = world.update_unit(replace(defender, controller="human"))
            self.assertEqual(friendly.attack_tiles(tiles[0]), {1})

    def test_entrenchment_reduces_bombardment_in_preview_and_resolution(self):
        defender = MapUnit("infantry", 2, controller="computer", defence=60)
        dug_in = defender.queue_recovery("defence", 1).recover(1)
        for kind in ("destroyer", "artillery"):
            attacker = MapUnit(kind, 0)
            tiles = [
                Tile(0, i * sqrt(3), attacker.spec.terrain if i == 0 else "Land")
                for i in range(3)
            ]
            world = WorldState(
                tiles,
                self.world(attacker, defender).players,
                round_number=2,
                units=(attacker, dug_in),
            )
            self.assertIn(
                "4 HP on a win or 1 HP", combat_prompt(world, attacker, dug_in)
            )
            for roll, damage in ((0, 4), (1, 1)):
                _, exchange = world.attack(tiles[0], 2, roll)
                self.assertEqual(
                    (exchange.attacker_damage, exchange.defender_damage), (0, damage)
                )

    def test_destroyers_still_need_an_open_sea_approach_to_attack_ships(self):
        ship = MapUnit("destroyer", 0)
        enemy = MapUnit("destroyer", 2, controller="computer")
        world = self.world(ship, enemy)
        _, exchange = world.attack(world.tiles[0], 2, 0)
        self.assertFalse(exchange.indirect)
        self.assertGreater(exchange.attacker_damage, 0)
        blocked = self.world(ship, enemy, MapUnit("transport", 1))
        self.assertFalse(blocked.attack_tiles(blocked.tiles[0]))

    def test_adjacent_land_units_retaliate_against_artillery(self):
        for kind in ("infantry", "tank", "artillery"):
            attacker = MapUnit("artillery", 0)
            defender = MapUnit(kind, 1, controller="computer")
            world = self.world(attacker, defender)
            self.assertNotIn("No retaliation", combat_prompt(world, attacker, defender))
            for roll in (0, 1):
                _, exchange = world.attack(world.tiles[0], 1, roll)
                self.assertGreater(exchange.attacker_damage, 0)

    def test_protected_shots_take_no_return_damage(self):
        for kind, enemy, distance in (
            ("destroyer", "transport", 3),
            ("artillery", "infantry", 2),
            ("artillery", "tank", 2),
        ):
            attacker = MapUnit(kind, 0, health=1)
            defender = MapUnit(enemy, distance, controller="computer")
            world = self.world(attacker, defender)
            self.assertIn("No retaliation", combat_prompt(world, attacker, defender))
            for roll in (0, 1):
                updated, exchange = world.attack(world.tiles[0], distance, roll)
                self.assertEqual(exchange.attacker_damage, 0)
                self.assertEqual(updated.unit_at(world.tiles[0]).health, 1)
                self.assertFalse(updated.attack_tiles(world.tiles[0]))

    def test_destroyer_can_sink_a_full_transport_on_half_its_wins(self):
        attacker = MapUnit("destroyer", 0)
        defender = MapUnit("transport", 1, controller="computer")
        world = self.world(attacker, defender)
        chance = attacker_win_chance(attacker, defender, world=world)
        self.assertIn(
            f"Chance to sink transport: {chance / 2:.1%}",
            combat_prompt(world, attacker, defender),
        )
        for roll, damage in (
            (0, 80),
            (chance * 19.5 / 440, 99),
            (chance * 20.5 / 440, 100),
            (chance, 5),
        ):
            updated, exchange = world.attack(world.tiles[0], 1, roll)
            self.assertEqual(exchange.defender_damage, damage)
            self.assertEqual(updated.statistics[0].units_destroyed, int(damage == 100))
            self.assertEqual(updated.statistics[1].units_lost, int(damage == 100))
            self.assertEqual(updated.unit_at(world.tiles[1]) is None, damage == 100)
            self.assertEqual(exchange.attacker_damage, 0)
        self.assertEqual(resolve_exchange(defender, attacker, 0).defender_damage, 30)
        self.assertEqual(
            resolve_exchange(
                attacker, replace(defender, kind="destroyer"), 0
            ).defender_damage,
            30,
        )
