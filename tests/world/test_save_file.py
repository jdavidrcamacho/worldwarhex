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
            {player.key for player in loaded.players},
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
                MapUnit("infantry", home_index, controller="computer"),
            ),
        )
        updated, exchange = world.attack(world.tiles[destination], home_index, 0)
        self.assertIsNotNone(exchange)
        save_world(self.path, updated)
        loaded = load_world(self.path)
        self.assertEqual(loaded, updated)
        self.assertEqual([unit.health for unit in loaded.units], [90, 65])
        self.assertFalse(loaded.attack_tiles(loaded.tiles[destination]))

    def test_landed_fleet_loads_as_a_division_with_its_round_action_spent(self):
        world = generate_world(Random(0))
        world = world.update_player(
            replace(
                world.active_player, resources=CapitalResources(1000, 1000, 2000, 20)
            )
        )
        heart = world.players[0].start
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

    def test_round_and_capital_changes_survive_loading(self):
        human, computer = self.world.players
        edited = replace(
            human,
            capital_name="North Harbor",
            resources=human.resources.increase("food"),
        )
        world = replace(self.world, players=(edited, computer), round_number=4)

        save_world(self.path, world)
        loaded = load_world(self.path)

        self.assertEqual(loaded, world)
        for player in loaded.players:
            self.assertTrue(any(tile is player.start for tile in loaded.tiles))

    def test_older_save_starts_at_round_one(self):
        save_world(self.path, self.world)
        data = json.loads(self.path.read_text(encoding="utf-8"))
        del data["round"]
        del data["increased_resources"]
        self.path.write_text(json.dumps(data), encoding="utf-8")

        self.assertEqual(load_world(self.path), self.world)

    def test_used_increases_survive_loading(self):
        world = self.world.increase_resource("food")
        save_world(self.path, world)

        loaded = load_world(self.path)

        self.assertEqual(loaded, world)
        self.assertIs(loaded.increase_resource("food"), loaded)
        self.assertEqual(
            loaded.next_round().increase_resource("food").players[0].resources.food,
            1002,
        )

    def test_unit_orders_survive_loading(self):
        home = self.world.players[0].start
        queued = self.world.produce(home, "infantry")
        ready = queued.next_round()
        destination = next(iter(ready.deployment_tiles(home, "infantry")))
        deployed = ready.deploy(home, "infantry", destination)
        for state in (queued, ready, deployed):
            with self.subTest(production=state.production):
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
        unit = replace(moved.units[0], name="First Division").queue_recovery("defence")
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
        legacy = json.loads(self.path.read_text(encoding="utf-8"))
        legacy["units"][0]["used_actions"] = ["rename", "deploy"]
        self.path.write_text(json.dumps(legacy), encoding="utf-8")
        self.assertEqual(
            load_world(self.path).units[0].used_actions, ("rename", "conquer")
        )
        self.assertEqual(loaded.next_round().units[0].defence, 60)

    def test_ownership_and_province_orders_survive_loading(self):
        home = self.world.players[0].start
        ready = self.world.produce(home, "infantry").next_round()
        index = next(iter(ready.deployment_tiles(home, "infantry")))
        tile = self.world.tiles[index]
        queued = ready.deploy(home, "infantry", index).next_round().conquer(tile)
        captured = queued.next_round().increase_resource("food", tile)
        self.assertEqual(captured.tiles[index].resources.food, tile.resources.food + 1)
        for state in (queued, captured):
            with self.subTest(state=state.round_number):
                save_world(self.path, state)
                self.assertEqual(load_world(self.path), state)
        previous = json.loads(self.path.read_text(encoding="utf-8"))
        previous["version"] = 2
        previous["province_production"] = [[index, {"pending": ["infantry"]}]]
        self.path.write_text(json.dumps(previous), encoding="utf-8")
        loaded = load_world(self.path)
        site = loaded.tiles[index]
        self.assertEqual(
            loaded.available_production(site),
            (site.resources.manpower, site.resources.factories),
        )
        self.assertEqual(loaded.next_round().production_at(site).ready, ("infantry",))

    def test_new_save_preserves_existing_file(self):
        save_world(self.path, self.world)
        original = self.path.read_bytes()

        with self.assertRaises(FileExistsError):
            save_world(self.path, replace(self.world, round_number=2), overwrite=False)

        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_older_save_gets_repeatable_land_resources(self):
        save_world(self.path, self.world)
        data = json.loads(self.path.read_text(encoding="utf-8"))
        for tile in data["tiles"]:
            del tile["resources"]
        original = json.dumps(data)
        self.path.write_text(original, encoding="utf-8")

        loaded = load_world(self.path)

        self.assertEqual(loaded, load_world(self.path))
        self.assertEqual(loaded.players, self.world.players)
        for tile in loaded.tiles:
            has_resources = tile.terrain == "Land" and tile.structure is None
            self.assertEqual(tile.resources is not None, has_resources)
        self.assertEqual(self.path.read_text(encoding="utf-8"), original)
