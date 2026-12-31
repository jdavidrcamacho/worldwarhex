import json
import unittest
from dataclasses import replace
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from world.capitals.resources import CapitalResources
from world.maps.generation import generate_world
from world.maps.player_setup import PlayerSetup
from world.maps.units import MapUnit
from world.save_file import load_world, save_world


class SaveFileTests(unittest.TestCase):
    def test_statistics_survive_reload_and_legacy_saves_start_tracking_on_load(self):
        queued = self.world.produce(self.world.active_player.start, "infantry")
        self.assertEqual(queued.statistics[0].manpower_used, 1000)
        self.assertEqual(queued.statistics[0].factories_used, 10)
        self.assertEqual(queued.statistics[0].units_built, 0)
        completed = queued.next_round()
        self.assertEqual(completed.statistics[0].units_built, 1)
        home = completed.active_player.start
        destination = min(completed.deployment_tiles(home, "infantry"))
        deployed = completed.deploy(home, "infantry", destination)
        self.assertEqual(deployed.statistics[0], completed.statistics[0])
        save_world(self.path, deployed)
        self.assertEqual(load_world(self.path), deployed)

        payload = json.loads(self.path.read_text())
        payload.pop("statistics")
        self.path.write_text(json.dumps(payload))
        legacy = load_world(self.path)
        self.assertEqual(legacy.statistics_start_round, deployed.round_number)
        self.assertEqual(legacy.statistics[0].units_built, 0)
        self.assertEqual(legacy.units, deployed.units)

    def test_generated_hills_survive_reload(self):
        world = generate_world(Random(42), map_type="Land")
        hills = [tile for tile in world.tiles if tile.feature == "Hills"]
        self.assertTrue(hills)
        self.assertTrue(all(tile.structure is None for tile in hills))
        save_world(self.path, world)
        self.assertEqual(load_world(self.path).tiles, world.tiles)

    def test_computer_personalities_persist_and_old_saves_default_to_balanced(self):
        styles = ("aggressive", "defensive", "industrial", "balanced")
        roster = tuple(
            PlayerSetup(color, color, "computer", style)
            for color, style in zip(("Blue", "Red", "Orange", "Green"), styles)
        )
        world = generate_world(Random(42), roster=roster, size=(28, 18))
        save_world(self.path, world)
        loaded = load_world(self.path)
        self.assertEqual(tuple(p.personality for p in loaded.players), styles)
        payload = json.loads(self.path.read_text())
        for player in payload["players"]:
            player.pop("personality")
        self.path.write_text(json.dumps(payload))
        self.assertTrue(
            all(p.personality == "balanced" for p in load_world(self.path).players)
        )
        payload["players"][0]["personality"] = "unknown"
        self.path.write_text(json.dumps(payload))
        with self.assertRaises(ValueError):
            load_world(self.path)

    def test_computer_only_match_reloads_and_advances(self):
        world = generate_world(
            Random(42),
            roster=(
                PlayerSetup("One", "Blue", "computer"),
                PlayerSetup("Two", "Red", "computer"),
            ),
            first_seat=1,
        ).next_turn()
        save_world(self.path, world)
        loaded = load_world(self.path)
        self.assertEqual(loaded, world)
        self.assertEqual(loaded.next_turn().round_number, 3)

    def test_new_and_previous_map_sizes_round_trip(self):
        for size in ((78, 50), (20, 20), (50, 50), (80, 80)):
            with self.subTest(size=size):
                world = generate_world(Random(42), size=size)
                save_world(self.path, world)
                self.assertEqual(load_world(self.path), world)

    def test_roster_active_seat_and_distinct_unit_ownership_survive_loading(self):
        world = generate_world(
            Random(42),
            roster=(
                PlayerSetup("Ada", "Red"),
                PlayerSetup("Grace", "Blue"),
                PlayerSetup("Lin", "Orange"),
            ),
        )
        starts = [player.start for player in world.players]
        for tile in starts:
            world = world.produce(tile, "infantry")
        world = world.next_round().next_turn()
        for tile in starts:
            destination = next(iter(world.deployment_tiles(tile, "infantry")))
            world = world.deploy(tile, "infantry", destination)
        save_world(self.path, world)
        loaded = load_world(self.path)
        self.assertEqual(loaded, world)
        self.assertEqual(loaded.active_player.name, "Grace")
        self.assertEqual(
            [loaded.unit_count(player) for player in loaded.players], [1, 1, 1]
        )
        self.assertEqual(
            {unit.controller for unit in loaded.units},
            {player.player_id for player in loaded.players},
        )

    def test_selected_first_seat_survives_loading(self):
        world = generate_world(
            Random(42),
            roster=(PlayerSetup("Ada", "Red"), PlayerSetup("Grace", "Blue")),
            first_seat=1,
        ).next_turn()
        save_world(self.path, world)
        loaded = load_world(self.path)
        self.assertEqual(loaded, world)
        following = loaded.next_turn()
        self.assertEqual(
            (following.active_player.name, following.round_number), ("Grace", 2)
        )

    def test_combat_damage_and_spent_action_survive_loading(self):
        home = self.world.players[0].start
        home_index = self.world.tiles.index(home)
        ready = self.world.produce(home, "infantry").next_round()
        destination = next(iter(ready.deployment_tiles(home, "infantry")))
        world = ready.deploy(home, "infantry", destination).next_round()
        world = replace(
            world,
            units=(
                *world.units,
                MapUnit("infantry", home_index, controller=ready.players[1].player_id),
            ),
        )
        updated, exchange = world.attack(world.tiles[destination], home_index, 0)
        self.assertIsNotNone(exchange)
        save_world(self.path, updated)
        loaded = load_world(self.path)
        self.assertEqual(loaded, updated)
        self.assertEqual(
            [unit.health for unit in loaded.units],
            [100 - exchange.attacker_damage, 100 - exchange.defender_damage],
        )
        self.assertFalse(loaded.attack_tiles(loaded.tiles[destination]))

    def test_landed_fleet_loads_as_a_division_with_its_round_action_spent(self):
        world = generate_world(Random(0))
        heart = world.players[0].start
        world = world.with_province(
            heart,
            replace(
                world.province_at(heart),
                resources=CapitalResources(1000, 1000, 2000, 20),
            ),
        )
        ready = world.produce(heart, "transport").next_round()
        water = next(iter(ready.deployment_tiles(heart, "transport")))
        fleet = ready.deploy(heart, "transport", water).next_round()
        coast = next(iter(fleet.landing_tiles(world.tiles[water])))
        landed = fleet.land_fleet(world.tiles[water], coast)
        save_world(self.path, landed)
        restored = load_world(self.path)
        self.assertEqual(restored, landed)
        self.assertEqual(restored.units[0].kind, "infantry")
        self.assertFalse(
            restored.units[0].can_use_action("attack", restored.round_number)
        )

    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "world.json"
        self.world = generate_world(Random(42))

    def test_rejects_dead_units_and_over_capacity_provinces(self):
        player = self.world.active_player
        index = self.world.graph.index(player.start)
        unit = MapUnit("infantry", index, controller=player.player_id)
        save_world(self.path, replace(self.world, units=(unit,)))
        payload = json.loads(self.path.read_text())
        payload["units"][0]["health"] = 0
        self.path.write_text(json.dumps(payload))
        with self.assertRaises(ValueError):
            load_world(self.path)
        payload["units"][0]["health"] = unit.health
        payload["provinces"][index]["resources"]["food"] = 5001
        self.path.write_text(json.dumps(payload))
        with self.assertRaises(ValueError):
            load_world(self.path)

    def test_reject_names_that_would_corrupt_combat_history(self):
        save_world(self.path, self.world)
        payload = json.loads(self.path.read_text())
        for name in ("Broken\nName", "A" * 513):
            payload["players"][0]["name"] = name
            self.path.write_text(json.dumps(payload))
            with self.assertRaises(ValueError):
                load_world(self.path)

    def test_active_conquest_order_requires_matching_claim(self):
        tile = next(
            t
            for t in self.world.tiles
            if t.terrain == "Land" and not self.world.owner(t)
        )
        unit = MapUnit(
            "infantry",
            self.world.graph.index(tile),
            controller=self.world.active_player.player_id,
        )
        world = replace(self.world, units=(unit,)).conquer(tile)
        save_world(self.path, replace(world, pending_conquests=()))
        with self.assertRaisesRegex(ValueError, "without a claim"):
            load_world(self.path)

    def test_legacy_recovery_cannot_stack_with_other_orders(self):
        world = self.world
        tile = next(
            t for t in world.tiles if t.terrain == "Land" and not world.owner(t)
        )
        unit = MapUnit(
            "infantry",
            world.graph.index(tile),
            controller=world.active_player.player_id,
            health=65,
            defence=50,
            recovery=("health", "defence"),
        )
        save_world(self.path, replace(world, units=(unit,)))
        self.assertEqual(load_world(self.path).units[0].recovery, ("health",))
        claiming = replace(unit, used_actions=("conquer",))
        save_world(
            self.path,
            replace(
                world,
                units=(claiming,),
                pending_conquests=((unit.tile_index, unit.controller),),
            ),
        )
        before = self.path.read_bytes()
        loaded = load_world(self.path)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertFalse(loaded.units[0].recovery)
        resolved = loaded.next_round()
        self.assertEqual(
            resolved.owner(resolved.tiles[unit.tile_index]).player_id, unit.controller
        )
        self.assertEqual(
            (resolved.units[0].health, resolved.units[0].defence), (65, 50)
        )
        invalid = replace(unit, used_actions=("attack", "conquer"))
        save_world(self.path, replace(world, units=(invalid,)))
        with self.assertRaisesRegex(ValueError, "conflicting unit orders"):
            load_world(self.path)

    def test_round_and_capital_changes_survive_loading(self):
        human, computer = self.world.players
        edited = replace(
            human,
            capital_name="North Harbor",
        )
        world = replace(
            self.world.increase_resource("food"),
            players=(edited, computer),
            round_number=4,
        )

        save_world(self.path, world)
        loaded = load_world(self.path)

        self.assertEqual(loaded, world)
        for player in loaded.players:
            self.assertTrue(any(tile is player.start for tile in loaded.tiles))

    def test_pre_release_save_versions_are_rejected_without_writing(self):
        for version in range(1, 6):
            with self.subTest(version=version):
                original = json.dumps({"version": version})
                self.path.write_text(original, encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "unsupported version"):
                    load_world(self.path)
                self.assertEqual(self.path.read_text(encoding="utf-8"), original)

    def test_used_increases_survive_loading(self):
        world = self.world.increase_resource("food")
        save_world(self.path, world)

        loaded = load_world(self.path)

        self.assertEqual(loaded, world)
        self.assertIs(loaded.increase_resource("food"), loaded)
        self.assertEqual(
            loaded.next_round()
            .increase_resource("food")
            .resources_at(loaded.players[0].start)
            .food,
            1200,
        )

    def test_old_industry_orders_remain_free_and_new_reservations_are_checked(self):
        home = self.world.active_player.start
        world = self.world.increase_resource("energy").increase_resource("factories")
        save_world(self.path, world)
        payload = json.loads(self.path.read_text())
        province = payload["provinces"][world.graph.index(home)]
        province["production"]["pending"] = ["infantry"]
        self.path.write_text(json.dumps(payload))
        with self.assertRaisesRegex(ValueError, "invalid production"):
            load_world(self.path)
        del province["construction_manpower"]
        self.path.write_text(json.dumps(payload))
        loaded = load_world(self.path)
        self.assertEqual(loaded.available_production(), (0, 2))
        self.assertEqual(loaded.next_round().available_production(), (1000, 12))

    def test_unit_orders_survive_loading(self):
        home = self.world.players[0].start
        queued = self.world.produce(home, "infantry")
        ready = queued.next_round()
        destination = next(iter(ready.deployment_tiles(home, "infantry")))
        deployed = ready.deploy(home, "infantry", destination)
        for state in (queued, ready, deployed):
            with self.subTest(production=state.production_at(home)):
                save_world(self.path, state)
                self.assertEqual(load_world(self.path), state)

    def test_movement_status_survives_loading(self):
        home = self.world.players[0].start
        ready = self.world.produce(home, "infantry").next_round()
        position = next(iter(ready.deployment_tiles(home, "infantry")))
        deployed = ready.deploy(home, "infantry", position)
        save_world(self.path, deployed)
        loaded_deployment = load_world(self.path)
        origin = loaded_deployment.tiles[position]
        capital_index = loaded_deployment.tiles.index(
            loaded_deployment.players[0].start
        )
        self.assertFalse(loaded_deployment.movement_tiles(origin))
        self.assertIs(loaded_deployment.move(origin, capital_index), loaded_deployment)
        self.assertFalse(
            loaded_deployment.units[0].can_use_action(
                "attack", loaded_deployment.round_number
            )
        )
        next_round = loaded_deployment.next_round()
        self.assertTrue(
            next_round.units[0].can_use_action("attack", next_round.round_number)
        )
        self.assertIn(capital_index, next_round.movement_tiles(origin))
        moved = next_round.move(origin, capital_index)
        self.assertNotEqual(next_round, moved)
        unit = replace(moved.units[0], name="First Division")
        moved = moved.update_unit(
            unit.use_action("rename", moved.round_number)
            .use_action("attack", moved.round_number)
            .use_action("conquer", moved.round_number)
        )
        save_world(self.path, moved)
        loaded = load_world(self.path)
        self.assertEqual(loaded, moved)
        self.assertFalse(loaded.movement_tiles(loaded.players[0].start))
        self.assertFalse(loaded.units[0].can_use_action("rename", loaded.round_number))
        self.assertFalse(loaded.units[0].can_use_action("attack", loaded.round_number))
        self.assertFalse(loaded.units[0].can_use_action("conquer", loaded.round_number))
        ready = loaded.next_round()
        self.assertEqual(ready.units[0].defence, 0)
        queued = ready.units[0].queue_recovery("defence", ready.round_number)
        save_world(self.path, ready.update_unit(queued))
        loaded = load_world(self.path)
        self.assertFalse(loaded.units[0].can_move(loaded.round_number))
        self.assertEqual(loaded.next_round().units[0].defence, 20)

    def test_ownership_and_province_orders_survive_loading(self):
        home = self.world.players[0].start
        ready = self.world.produce(home, "infantry").next_round()
        index = next(iter(ready.deployment_tiles(home, "infantry")))
        tile = self.world.tiles[index]
        queued = ready.deploy(home, "infantry", index).next_round().conquer(tile)
        captured = queued.next_round().increase_resource("food", tile)
        self.assertEqual(
            captured.resources_at(tile).food, queued.resources_at(tile).food + 100
        )
        for state in (queued, captured):
            with self.subTest(state=state.round_number):
                save_world(self.path, state)
                self.assertEqual(load_world(self.path), state)

    def test_capital_capture_and_terminal_result_round_trip(self):
        capital = self.world.players[1].start
        index = self.world.tiles.index(capital)
        world = replace(
            self.world,
            units=(
                MapUnit("infantry", index, controller=self.world.players[0].player_id),
            ),
        ).conquer(capital)
        save_world(self.path, world)
        pending = load_world(self.path)
        self.assertEqual(pending, world)
        finished = pending.next_round()
        save_world(self.path, finished)
        self.assertEqual(load_world(self.path), finished)
        self.assertEqual(finished.result.winner_id, self.world.players[0].player_id)
        self.assertEqual(
            finished.owner(capital).player_id, self.world.players[0].player_id
        )

    def test_new_save_preserves_existing_file(self):
        save_world(self.path, self.world)
        original = self.path.read_bytes()

        with self.assertRaises(FileExistsError):
            save_world(self.path, replace(self.world, round_number=2), overwrite=False)

        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_invalid_map_colors_coordinates_and_duplicate_orders_are_rejected(self):
        save_world(self.path, self.world)
        original = self.path.read_text()
        for field in ("color", "coordinate", "orders"):
            with self.subTest(field=field):
                payload = json.loads(original)
                if field == "color":
                    payload["players"][1]["color"] = payload["players"][0][
                        "color"
                    ].upper()
                elif field == "coordinate":
                    payload["tiles"][0]["x"] = False
                else:
                    home = payload["players"][0]["start"]
                    payload["provinces"][home]["increases"] = ["energy", "energy"]
                self.path.write_text(json.dumps(payload))
                with self.assertRaises(ValueError):
                    load_world(self.path)

    def test_deeply_nested_json_reports_a_load_error(self):
        self.path.write_text("[" * 10000 + "]" * 10000)
        with self.assertRaises(ValueError):
            load_world(self.path)

    def test_legacy_tank_reservation_lasts_until_completion(self):
        home = self.world.active_player.start
        province = replace(
            self.world.province_at(home),
            resources=CapitalResources(1000, 1000, 4000, 40),
        )
        queued = self.world.with_province(home, province).produce(home, "tank")
        save_world(self.path, queued)
        data = json.loads(self.path.read_text())
        for player in data["players"]:
            del player["personality"]
        data["version"] = 6
        data["statistics"]["players"][0]["manpower_used"] = 500
        # Both 1.2.0 and 1.2.2 saved v6 files without personalities.
        for price in (25, 40):
            data["statistics"]["players"][0]["factories_used"] = price
            self.path.write_text(json.dumps(data))
            restored = load_world(self.path)
            self.assertEqual(restored.available_production(home), (500, 40 - price))
            save_world(self.path, restored)
            self.assertEqual(load_world(self.path), restored)
            ready = restored.next_round()
            self.assertEqual(ready.available_production(home), (1000, 40))
            self.assertEqual(ready.production_at(home).ready, ("tank",))
            self.assertEqual(ready.production_at(home).legacy_tanks, 0)
        data["provinces"][data["players"][0]["start"]]["production"]["legacy_tanks"] = 2
        self.path.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "tank reservation"):
            load_world(self.path)

    def test_sixth_player_can_resume_turn(self):
        colors = ("Blue", "Red", "Orange", "Yellow", "Green", "Indigo")
        roster = tuple(PlayerSetup(c, c) for c in colors)
        world = generate_world(Random(42), roster=roster, first_seat=5)
        save_world(self.path, world)
        self.assertEqual(load_world(self.path), world)
        self.assertEqual(world.active_player.player_id, "player-6")

    def test_absolute_army_cap_allows_old_armies_above_current_tile_limit(self):
        home = self.world.active_player.start
        world = self.world.produce(home, "infantry")
        queue = replace(world.production_at(home), ready=("infantry",) * 34)
        world = world.with_production(home, queue)
        save_world(self.path, world)
        self.assertEqual(load_world(self.path), world)
        self.assertEqual(world.player_unit_count, 35)
        unit = MapUnit(
            "infantry",
            world.graph.index(home),
            controller=world.active_player.player_id,
        )
        save_world(self.path, replace(world, units=(unit,)))
        with self.assertRaisesRegex(ValueError, "maximum army"):
            load_world(self.path)

    def test_old_orders_keep_prices_alongside_new_orders(self):
        home = self.world.active_player.start
        province = replace(
            self.world.province_at(home),
            resources=CapitalResources(1100, 1100, 5500, 55),
        )
        queued = self.world.with_province(home, province).produce(home, "tank")
        save_world(self.path, queued)
        data = json.loads(self.path.read_text())
        data["version"] = 7
        self.path.write_text(json.dumps(data))
        loaded = load_world(self.path)
        self.assertEqual(loaded.available_production(home), (600, 30))
        mixed = loaded.production_at(home).queue("tank")
        self.assertEqual(mixed.available(1100, 55), (0, 0))
        self.assertEqual(mixed.advance().legacy_pending, 0)
        save_world(self.path, loaded)
        self.assertEqual(load_world(self.path), loaded)

    def test_only_migrated_artillery_claims_can_finish(self):
        index = next(
            i for i, p in enumerate(self.world.provinces) if p and not p.owner_id
        )
        key = self.world.active_player.player_id
        gun = MapUnit("artillery", index, controller=key, used_actions=("conquer",))
        claimed = replace(self.world, units=(gun,), pending_conquests=((index, key),))
        save_world(self.path, claimed)
        with self.assertRaisesRegex(ValueError, "invalid unit actions"):
            load_world(self.path)
        data = json.loads(self.path.read_text())
        data["units"][0].pop("legacy_claim", None)
        data["version"] = 7
        self.path.write_text(json.dumps(data))
        migrated = load_world(self.path)
        self.assertTrue(migrated.units[0].legacy_claim)
        save_world(self.path, migrated)
        completed = load_world(self.path).next_round()
        self.assertEqual(completed.provinces[index].owner_id, key)
        self.assertFalse(completed.units[0].legacy_claim)
        self.assertFalse(
            completed.units[0].can_use_action("conquer", completed.round_number)
        )
