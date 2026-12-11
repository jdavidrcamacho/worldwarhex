import unittest
from math import sqrt

from world.maps.hexes import Tile
from world.maps.model import Player, WorldState


class ProductionTests(unittest.TestCase):
    def setUp(self):
        self.home = Tile(0, 0, "Land")
        self.enemy = Tile(3, 0, "Land")
        self.sea = Tile(1.5, sqrt(3) / 2, "Sea")
        self.human = Player("Player", "human", "#d64545", self.home, "Home")
        self.computer = Player("Computer", "computer", "#348ce0", self.enemy, "Enemy")
        self.world = WorldState(
            [self.home, self.enemy, self.sea], (self.human, self.computer)
        )

    def test_orders_reserve_capacity_until_next_round_and_deploy_once(self):
        queued = self.world.produce(self.home, "division")
        self.assertEqual(queued.production.available(1000, 10), (0, 0))
        self.assertIs(queued.produce(self.home, "fleet"), queued)
        self.assertIs(queued.deploy(self.home, "division"), queued)

        ready = queued.next_round()
        self.assertEqual(ready.production.available(1000, 10), (1000, 10))
        self.assertTrue(ready.can_deploy(self.home, "division"))
        deployed = ready.deploy(self.home, "division")
        self.assertEqual(deployed.production.deployed, ("division",))
        self.assertIs(deployed.deploy(self.home, "division"), deployed)

    def test_fleet_requires_owned_coastal_land(self):
        self.assertTrue(self.world.can_produce(self.home, "fleet"))
        self.assertIs(self.world.produce(self.enemy, "fleet"), self.world)
        self.assertIs(self.world.produce(self.sea, "fleet"), self.world)
        inland = WorldState([self.home, self.enemy], (self.human, self.computer))
        self.assertFalse(inland.supports_unit(self.home, "fleet"))
        self.assertTrue(inland.can_produce(self.home, "division"))
