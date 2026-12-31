"""Round resolution and persistence across all three game modes."""

import json
import unittest
from dataclasses import replace
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from world.ai.military import manage_military
from world.ai.territory import targets
from world.capitals.names import CITY_NAMES, validate_city_name
from world.maps.generation import generate_world
from world.maps.terrain import LAND_ONLY
from world.maps.units import MapUnit, Supply
from world.rules.game_mode import GameMode, VictorySettings
from world.save_file import load_world, save_world


class VictoryTests(unittest.TestCase):
    def test_saved_modes_use_current_display_names(self):
        for key, label in (
            ("capital_conquest", "Capture the Capital"),
            ("total_conquest", "Total Conquest"),
            ("territorial_domination", "World Domination · 75%"),
        ):
            self.assertEqual(VictorySettings(GameMode(key), 75).label, label)

    def setUp(self):
        self.world = generate_world(Random(42), size=(28, 18), map_type=LAND_ONLY)
        self.a, self.b = self.world.players
        self.free = [i for i, p in enumerate(self.world.provinces) if not p.owner_id]
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "game.json"

    def capture(self, w, tile):
        unit = MapUnit("infantry", w.graph.index(tile), controller=self.a.player_id)
        return replace(w, units=(unit,)).conquer(tile).next_round()

    def check_save(self, w):
        save_world(self.path, w)
        self.assertEqual(load_world(self.path), w)

    def test_city_names_stay_with_their_tiles(self):
        self.assertEqual(len(CITY_NAMES), 100)
        self.assertEqual(
            len({validate_city_name(n).casefold() for n in CITY_NAMES}), 100
        )
        world = replace(
            self.world, victory_settings=VictorySettings(GameMode.TOTAL_CONQUEST)
        )
        site = world.tiles[self.free[0]]
        world = world.with_province(
            site, replace(world.province_at(site), owner_id=self.b.player_id)
        )
        world = self.capture(world, self.b.start)
        new_name = world.city_name(site)
        self.assertIn(new_name, CITY_NAMES)
        self.assertNotIn(new_name, (self.a.capital_name, self.b.capital_name))
        self.assertEqual(world.city_name(self.b.start), self.b.capital_name)
        self.assertIs(world.rename_city(site, "Forbidden"), world)
        with self.assertRaises(ValueError):
            world.rename_city(self.b.start, "  ")
        world = world.rename_city(self.b.start, "New Valestra")
        self.assertEqual(world.city_name(self.b.start), "New Valestra")
        self.assertEqual(world.city_name(site), new_name)
        self.assertEqual(world.city_name(self.a.start), self.a.capital_name)
        self.check_save(world)

    def test_repeated_relocation_and_supply(self):
        for mode in (GameMode.TOTAL_CONQUEST, GameMode.TERRITORIAL_DOMINATION):
            w = replace(self.world, victory_settings=VictorySettings(mode))
            for i, (m, f) in zip(self.free, [(50, 2), (100, 1), (100, 2), (100, 2)]):
                p = w.provinces[i]
                resources = replace(
                    p.resources, manpower=m, food=100, energy=200, factories=f
                )
                w = w.with_province(
                    w.tiles[i],
                    replace(p, owner_id=self.b.player_id, resources=resources),
                )
            home = self.b.start
            for n in (2, 3, 1, 0):
                w = self.capture(w, home)
                self.assertIsNone(w.capital_player(home))
                self.assertIs(
                    w.supply_at(w.graph.index(home), self.a.player_id), Supply.FRIENDLY
                )
                home = w.tiles[self.free[n]]
                self.assertEqual(w.capital_tile(self.b), home)
                self.assertEqual(
                    w.supply_at(self.free[n], self.b.player_id), Supply.CAPITAL
                )
                self.assertIn(self.free[n], targets(w, self.a.player_id))
                self.assertIsNone(w.result)
                self.check_save(w)
            w = self.capture(w, home)
            self.assertTrue(w.players[1].eliminated)
            self.assertEqual(bool(w.result), mode == GameMode.TOTAL_CONQUEST)
            self.check_save(w)

    def test_exact_threshold_includes_neutral_and_excludes_sea(self):
        for count in (69, 70, 71):
            w = self.world
            indices = set(self.free[:98]) | {w.graph.index(p.start) for p in w.players}
            tiles = [
                t if i in indices else replace(t, terrain="Sea", feature=None)
                for i, t in enumerate(w.tiles)
            ]
            w = replace(
                w,
                tiles=tiles,
                provinces=(),
                victory_settings=VictorySettings(GameMode.TERRITORIAL_DOMINATION),
            )
            for i in self.free[: count - 1]:
                w = w.with_province(
                    w.tiles[i], replace(w.provinces[i], owner_id=self.a.player_id)
                )
            w = w.next_round()
            self.assertEqual(bool(w.result), count >= 70)
            self.assertFalse(w.players[1].eliminated)
            self.check_save(w)

    def test_ai_defends_relocated_capital_before_claiming_neutral_land(self):
        w = replace(
            self.world, victory_settings=VictorySettings(GameMode.TOTAL_CONQUEST)
        )
        home = self.free[0]
        tile = w.tiles[home]
        w = w.with_province(tile, replace(w.provinces[home], owner_id=self.b.player_id))
        w = self.capture(w, self.b.start)
        neighbor = next(
            i for i in w.graph.neighbors[home] if not w.provinces[i].owner_id
        )
        guard = MapUnit("tank", neighbor, controller=self.b.player_id)
        enemy = MapUnit("infantry", home, controller=self.a.player_id)
        w = replace(w, units=(guard, enemy))
        updated = manage_military(w, self.b.player_id, lambda: 0)
        self.assertIn("attack", updated.units[0].used_actions)
        self.assertLess(updated.units[1].health, enemy.health)

    def test_mutual_capture_relocates_both_capitals(self):
        w = replace(
            self.world, victory_settings=VictorySettings(GameMode.TOTAL_CONQUEST)
        )
        w = replace(
            w,
            units=tuple(
                MapUnit(
                    "infantry", w.graph.index(enemy.start), controller=player.player_id
                )
                for player, enemy in ((self.a, self.b), (self.b, self.a))
            ),
        )
        w = w.conquer(self.a.start).conquer(self.b.start).next_round()
        self.assertIsNone(w.result)
        self.assertEqual(w.capital_tile(self.a), self.b.start)
        self.assertEqual(w.capital_tile(self.b), self.a.start)
        self.check_save(w)

    def test_legacy_and_invalid_settings(self):
        self.check_save(self.world)
        data = json.loads(self.path.read_text())
        for value in (50, 101, 70.5, True):
            data["victory_settings"]["territory_percent"] = value
            self.path.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                load_world(self.path)
        data["victory_settings"]["territory_percent"] = 70
        data["provinces"][self.free[0]]["capital_of"] = self.a.player_id
        self.path.write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            load_world(self.path)
        data["version"] = 6
        del data["victory_settings"]
        for p in data["provinces"]:
            del p["capital_of"]
        self.path.write_text(json.dumps(data))
        self.assertEqual(load_world(self.path), self.world)
