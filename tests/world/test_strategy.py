"""Gameplay and compatibility checks for the extended strategy rules."""

import json
import unittest
from dataclasses import replace
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from world.maps.combat import attacker_win_chance
from world.maps.generation import generate_world
from world.maps.hexes import DEFENCE_BONUS
from world.maps.player_setup import PlayerSetup
from world.maps.terrain import LAND_ONLY
from world.maps.units import MapUnit
from world.save_file import load_world, save_world


class StrategyTests(unittest.TestCase):
    def setUp(self):
        roster = tuple(PlayerSetup(name, name) for name in ("Red", "Blue", "Green"))
        self.world = generate_world(
            Random(42), roster=roster, size=(28, 18), map_type=LAND_ONLY
        )
        self.unit = MapUnit(
            "infantry", 150, controller="player-1", health=60, attack=30, defence=20
        )

    def test_entrenchment_grows_consecutively_and_resets(self):
        first = self.unit.queue_recovery("defence", 1).recover(1)
        second = first.queue_recovery("defence", 2).recover(2)
        self.assertEqual((first.defence, second.defence), (40, 70))
        rested = second.recover(3)
        self.assertFalse(rested.entrenched)
        self.assertEqual(rested.queue_recovery("defence", 4).recover(4).defence, 95)
        self.assertEqual(
            replace(second, defence=95).queue_recovery("defence", 3).recover(3).defence,
            100,
        )

    def test_isolated_unit_cannot_repair_or_resupply_even_at_resolution(self):
        isolated = replace(self.world, units=(self.unit,))
        neighbor = isolated.tiles[151]
        supplied = isolated.with_province(
            neighbor, replace(isolated.provinces[151], owner_id="player-1")
        )
        for stat in ("health", "attack"):
            self.assertFalse(isolated.can_recover(self.unit, stat))
            self.assertTrue(supplied.can_recover(self.unit, stat))
            queued = self.unit.queue_recovery(stat, 1)
            self.assertEqual(
                isolated.update_unit(queued).next_round().units[0], self.unit
            )
            self.assertEqual(
                getattr(supplied.update_unit(queued).next_round().units[0], stat),
                getattr(self.unit, stat) + (10 if stat == "health" else 20),
            )
        self.assertTrue(isolated.can_recover(self.unit, "defence"))

    def test_features_stop_tanks_and_change_resolved_combat_odds(self):
        tank = MapUnit("tank", 150, controller="player-1")
        enemy = MapUnit("infantry", 151, controller="player-2")
        plain = attacker_win_chance(tank, enemy)
        for feature in DEFENCE_BONUS:
            tiles = self.world.tiles.copy()
            tiles[151] = replace(tiles[151], feature=feature)
            world = replace(self.world, tiles=tiles, units=(tank,))
            self.assertIn(151, world.movement_tiles(tiles[150]))
            self.assertNotIn(152, world.movement_tiles(tiles[150]))
            chance = attacker_win_chance(tank, enemy, tiles[151])
            self.assertLess(chance, plain)
            fought, exchange = replace(world, units=(tank, enemy)).attack(
                tiles[150], 151, (chance + plain) / 2
            )
            self.assertFalse(exchange.attacker_won)
            self.assertEqual([u.experience for u in fought.units], [1, 1])
            self.assertGreater(
                attacker_win_chance(replace(tank, experience=1), enemy), plain
            )

    def test_every_player_sees_remote_units_and_third_party_history(self):
        near = MapUnit("tank", 151, controller="player-2")
        far = MapUnit("tank", 300, controller="player-3")
        world = replace(self.world, units=(self.unit, near, far))
        self.assertEqual(world.visible_units(), (self.unit, near, far))
        fought, _ = world.attack(world.tiles[150], 151, 0)
        self.assertIn("attacked Blue", fought.visible_history()[0])
        self.assertEqual(
            replace(fought, active_seat=2).visible_history(), fought.visible_history()
        )
        captured = world.conquer(world.tiles[150]).next_round()
        self.assertIn("captured", captured.visible_history()[0])

    def test_save_compatibility_and_new_fields(self):
        unit = replace(self.unit, experience=3, entrenched=True)
        world = replace(self.world, units=(unit,)).record_event(
            "player-1", "player-2", "attacked Blue"
        )
        with TemporaryDirectory() as folder:
            path = Path(folder) / "test.json"
            save_world(path, world)
            self.assertEqual(load_world(path), world)
            data = json.loads(path.read_text())
            data["units"][0]["experience"] = 11
            path.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                load_world(path)
            del (
                data["history"],
                data["units"][0]["experience"],
                data["units"][0]["entrenched"],
            )
            for tile in data["tiles"]:
                del tile["feature"]
            path.write_text(json.dumps(data))
            old = load_world(path)
            self.assertEqual(old.units, (self.unit,))
            self.assertFalse(old.history)
