import unittest
from random import Random

from world.maps.generation import generate_world


class RoundIncreaseTests(unittest.TestCase):
    def test_each_resource_increases_once_per_round(self):
        world = generate_world(Random(42))
        after_food = world.increase_resource("food")
        self.assertIs(after_food.increase_resource("food"), after_food)

        updated = after_food.increase_resource("energy")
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
            1002,
        )

    def test_capacity_block_does_not_use_the_increase(self):
        world = generate_world(Random(42))
        self.assertIs(world.increase_resource("manpower"), world)
        self.assertIs(world.increase_resource("factories"), world)

        updated = world.increase_resource("food").increase_resource("manpower")
        self.assertEqual(updated.resources_at(updated.players[0].start).manpower, 1001)
        self.assertEqual(
            updated.increases_at(world.active_player.start), {"food", "manpower"}
        )
        self.assertIs(updated.increase_resource("manpower"), updated)
