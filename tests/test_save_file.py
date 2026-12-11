import json
import unittest
from dataclasses import replace
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from world.maps.generation import generate_world
from world.save_file import load_world, save_world


class SaveFileTests(unittest.TestCase):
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
        queued = self.world.produce(home, "division")
        ready = queued.next_round()
        deployed = ready.deploy(home, "division")
        for state in (queued, ready, deployed):
            with self.subTest(production=state.production):
                save_world(self.path, state)
                self.assertEqual(load_world(self.path), state)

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
