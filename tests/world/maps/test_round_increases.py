import unittest
from dataclasses import replace
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from world.capitals.resources import CapitalResources
from world.maps.generation import generate_world
from world.save_file import load_world, save_world


class RoundIncreaseTests(unittest.TestCase):
    def test_industry_reserves_local_manpower_until_round_end(self):
        world = generate_world(Random(42))
        home, other = (p.start for p in world.players)
        energy = world.increase_resource("energy", home)
        self.assertEqual(energy.available_production(home), (900, 10))
        built = energy.increase_resource("factories", home)
        self.assertEqual(built.available_production(home), (700, 12))
        self.assertEqual(built.resources_at(home).manpower, 1000)
        self.assertEqual(built.available_production(other), (1000, 10))
        self.assertIs(built.produce(home, "infantry"), built)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "game.json"
            save_world(path, built)
            loaded = load_world(path)
        self.assertEqual(loaded, built)
        advanced = loaded.next_round()
        self.assertEqual(advanced.available_production(home), (1000, 12))
        self.assertTrue(advanced.can_produce(home, "infantry"))

    def test_military_orders_reserve_workers_before_construction(self):
        world = generate_world(Random(42))
        home = world.active_player.start
        province = world.province_at(home)
        world = world.with_province(
            home, replace(province, resources=CapitalResources(1000, 1000, 1200, 10))
        )
        queued = world.produce(home, "infantry")
        for resource in ("energy", "factories"):
            self.assertIs(queued.increase_resource(resource), queued)
        self.assertEqual(queued.remaining_increases(world.active_player.player_id), 10)
        raised = queued.increase_resource("food").increase_resource("manpower")
        self.assertIs(raised.increase_resource("factories"), raised)
        self.assertEqual(
            raised.increase_resource("energy").available_production(), (0, 0)
        )

    def test_factory_and_infantry_can_share_exact_capacity(self):
        world = generate_world(Random(42))
        home = world.active_player.start
        for manpower in (1199, 1200):
            resources = CapitalResources(manpower, 1200, 1200, 10)
            before = world.with_province(
                home, replace(world.province_at(home), resources=resources)
            )
            for first in ("factory", "infantry"):
                with self.subTest(manpower=manpower, first=first):
                    if first == "factory":
                        first_order = before.increase_resource("factories")
                        both = first_order.produce(home, "infantry")
                    else:
                        first_order = before.produce(home, "infantry")
                        both = first_order.increase_resource("factories")
                    if manpower == 1199:
                        self.assertIs(both, first_order)
                    else:
                        self.assertEqual(both.available_production(), (0, 2))

    def test_player_budget_is_shared_across_provinces_and_survives_reload(self):
        world = generate_world(Random(42))
        human, computer = world.players
        provinces = [
            tile
            for tile in world.tiles
            if tile.terrain == "Land" and world.owner(tile) is None
        ][:3]
        for tile in provinces:
            world = world.with_province(
                tile,
                replace(
                    world.province_at(tile),
                    owner_id=human.player_id,
                    resources=CapitalResources(1000, 1001, 1200, 10),
                ),
            )
        for tile in provinces[:2]:
            for resource in ("food", "energy", "manpower", "factories"):
                world = world.increase_resource(resource, tile)
        world = world.increase_resource("food", provinces[2])
        self.assertEqual(world.remaining_increases(human.player_id), 1)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "game.json"
            save_world(path, world)
            world = load_world(path)
        world = world.increase_resource("energy", provinces[2])
        self.assertEqual(world.remaining_increases(human.player_id), 0)
        self.assertIs(world.increase_resource("food"), world)
        world = world.increase_resource("food", computer.start)
        self.assertEqual(world.remaining_increases(computer.player_id), 9)
        advanced = world.next_round()
        self.assertEqual(advanced.remaining_increases(human.player_id), 10)
        self.assertEqual(advanced.remaining_increases(computer.player_id), 10)
        self.assertIsNot(advanced.increase_resource("food"), advanced)

    def test_each_resource_increases_once_per_round(self):
        world = generate_world(Random(42))
        after_food = world.increase_resource("food")
        self.assertIs(after_food.increase_resource("food"), after_food)

        updated = after_food.increase_resource("energy")
        self.assertEqual(updated.resources_at(world.active_player.start).energy, 1200)
        self.assertEqual(updated.remaining_increases(world.active_player.player_id), 8)
        self.assertEqual(
            updated.increases_at(world.active_player.start), {"food", "energy"}
        )
        self.assertIs(updated.increase_resource("energy"), updated)

        next_round = updated.next_round()
        self.assertEqual(next_round.round_number, 2)
        self.assertEqual(next_round.increases_at(world.active_player.start), set())
        self.assertEqual(
            next_round.increase_resource("food")
            .resources_at(world.active_player.start)
            .food,
            1200,
        )

    def test_capacity_block_does_not_use_the_increase(self):
        world = generate_world(Random(42))
        self.assertIs(world.increase_resource("manpower"), world)
        self.assertIs(world.increase_resource("factories"), world)

        updated = world.increase_resource("food").increase_resource("manpower")
        self.assertEqual(updated.resources_at(updated.players[0].start).manpower, 1100)
        self.assertEqual(
            updated.increases_at(world.active_player.start), {"food", "manpower"}
        )
        self.assertIs(updated.increase_resource("manpower"), updated)
