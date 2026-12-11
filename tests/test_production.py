import unittest
from dataclasses import replace
from math import sqrt

from world.capitals.resources import CapitalResources
from world.maps.hexes import Tile
from world.maps.model import Player, WorldState
from world.maps.production import unit_capacity


class ProductionTests(unittest.TestCase):
    def setUp(self):
        self.home = Tile(0, 0, "Land")
        self.enemy = Tile(3, 0, "Land")
        self.sea = Tile(1.5, sqrt(3) / 2, "Sea")
        self.land = Tile(1.5, -sqrt(3) / 2, "Land")
        self.human = Player("Player", "human", "#d64545", self.home, "Home")
        self.computer = Player("Computer", "computer", "#348ce0", self.enemy, "Enemy")
        self.world = WorldState(
            [self.home, self.enemy, self.sea, self.land], (self.human, self.computer)
        )

    def test_orders_reserve_capacity_until_next_round_and_deploy_once(self):
        queued = self.world.produce(self.home, "division")
        self.assertEqual(queued.production.available(1000, 10), (0, 0))
        self.assertIs(queued.produce(self.home, "fleet"), queued)
        self.assertIs(queued.deploy(self.home, "division", 3), queued)

        ready = queued.next_round()
        self.assertEqual(ready.production.available(1000, 10), (1000, 10))
        self.assertTrue(ready.can_deploy(self.home, "division"))
        deployed = ready.deploy(self.home, "division", 3)
        self.assertEqual(deployed.production.deployed, ("division",))
        self.assertIs(deployed.deploy(self.home, "division", 3), deployed)

    def test_deploy_requires_an_empty_adjacent_hex_of_the_right_terrain(self):
        ready = self.world.produce(self.home, "division").next_round()
        self.assertEqual(ready.deployment_tiles(self.home, "division"), {3})
        self.assertIs(ready.deploy(self.home, "division", 2), ready)
        self.assertIs(ready.deploy(self.home, "division", 1), ready)
        deployed = ready.deploy(self.home, "division", 3)
        second = deployed.produce(self.home, "division").next_round()
        self.assertFalse(second.can_deploy(self.home, "division"))
        self.assertEqual(second.production.ready, ("division",))

    def test_fleet_requires_owned_coastal_land(self):
        self.assertTrue(self.world.can_produce(self.home, "fleet"))
        ready = self.world.produce(self.home, "fleet").next_round()
        self.assertEqual(ready.deployment_tiles(self.home, "fleet"), {2})
        self.assertIs(ready.deploy(self.home, "fleet", 3), ready)
        self.assertEqual(ready.deploy(self.home, "fleet", 2).units[0].tile_index, 2)
        computer_order = self.world.produce(self.enemy, "fleet")
        self.assertEqual(computer_order.production_at(self.enemy).pending, ("fleet",))
        self.assertEqual(computer_order.available_production(self.home), (1000, 10))
        self.assertEqual(computer_order.available_production(self.enemy), (0, 0))
        self.assertEqual(computer_order.unit_count(self.computer), 1)
        self.assertEqual(computer_order.player_unit_count, 0)
        self.assertIs(self.world.produce(self.sea, "fleet"), self.world)
        inland = WorldState([self.home, self.enemy], (self.human, self.computer))
        self.assertFalse(inland.supports_unit(self.home, "fleet"))
        self.assertTrue(inland.can_produce(self.home, "division"))

    def test_capacity_is_two_per_controlled_tile_up_to_twenty(self):
        self.assertEqual(self.human.unit_limit, 2)
        self.assertEqual(self.computer.unit_limit, 2)
        self.assertEqual(
            [unit_capacity(tiles) for tiles in (0, 3, 10, 11)], [0, 6, 20, 20]
        )

    def test_divisions_and_fleets_share_capacity_through_production_and_deployment(
        self,
    ):
        rich = CapitalResources(manpower=3000, food=3000, energy=3000, factories=30)
        world = replace(
            self.world, players=(replace(self.human, resources=rich), self.computer)
        )
        queued = (
            world.produce(self.home, "division")
            .next_round()
            .produce(self.home, "fleet")
        )
        self.assertEqual(queued.player_unit_count, 2)
        for kind in ("division", "fleet"):
            self.assertIs(queued.produce(self.home, kind), queued)

        ready = queued.next_round()
        deployed = ready.deploy(self.home, "division", 3)
        self.assertEqual(deployed.player_unit_count, 2)
        self.assertTrue(deployed.can_deploy(self.home, "fleet"))
        self.assertIs(deployed.produce(self.home, "division"), deployed)

    def test_deleting_a_unit_frees_its_slot_without_removing_ready_orders(self):
        ready = self.world.produce(self.home, "division").next_round()
        deployed = ready.deploy(self.home, "division", 3)
        self.assertIs(deployed.delete_unit(self.land), deployed)

        full = deployed.next_round().produce(self.home, "fleet").next_round()
        self.assertEqual(full.player_unit_count, 2)
        self.assertFalse(full.can_produce(self.home, "division"))
        deleted = full.delete_unit(self.land)
        self.assertIsNone(deleted.unit_at(self.land))
        self.assertEqual(deleted.production.ready, ("fleet",))
        self.assertEqual(deleted.player_unit_count, 1)
        self.assertTrue(deleted.can_produce(self.home, "division"))
