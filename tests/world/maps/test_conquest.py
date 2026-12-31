import unittest
from dataclasses import replace
from math import sqrt

from world.capitals.resources import CapitalResources
from world.maps.hexes import Tile
from world.maps.model import Player, WorldState
from world.maps.units import MapUnit


class ConquestTests(unittest.TestCase):
    def setUp(self):
        self.home = Tile(0, 0, "Land")
        self.target = Tile(
            0,
            sqrt(3),
            "Land",
        )
        self.frontier = Tile(0, 2 * sqrt(3), "Land")
        self.enemy = Tile(0, 3 * sqrt(3), "Land")
        players = (
            Player("Player", "human", "#d64545", self.home, "Home", "human"),
            Player("Computer", "computer", "#348ce0", self.enemy, "Enemy", "computer"),
        )
        self.world = WorldState(
            [self.home, self.target, self.frontier, self.enemy],
            players,
            units=(MapUnit("infantry", 1),),
        )

        self.world = self.world.with_province(
            self.target,
            replace(
                self.world.province_at(self.target),
                resources=CapitalResources(999, 999, 999, 9),
            ),
        )

    def test_conquest_resolves_next_round_and_opens_local_production(self):
        queued = self.world.conquer(self.target)
        self.assertIsNone(queued.owner(self.target))
        self.assertFalse(queued.can_produce(self.target, "infantry"))
        self.assertFalse(queued.units[0].can_use_action("attack", queued.round_number))
        captured = queued.next_round()
        self.assertIs(captured.owner(self.target), captured.players[0])
        self.assertEqual(captured.unit_limit(captured.players[0]), 2)
        self.assertFalse(captured.can_conquer(self.target))

        self.assertFalse(captured.can_produce(self.target, "infantry"))
        self.assertIs(captured.increase_resource("factories", self.target), captured)
        self.assertIs(captured.increase_resource("manpower", self.target), captured)
        raised = captured.increase_resource("energy", self.target)
        raised = raised.increase_resource("factories", raised.tiles[1])
        raised = raised.increase_resource("food", raised.tiles[1])
        raised = raised.increase_resource("manpower", raised.tiles[1])
        target = raised.tiles[1]
        self.assertIs(raised.increase_resource("energy", target), raised)
        self.assertEqual(raised.increases_at(self.home), frozenset())
        self.assertEqual(raised.available_production(target), (799, 11))
        self.assertIs(raised.produce(target, "infantry"), raised)
        producing = raised.next_round().produce(target, "infantry")
        self.assertEqual(producing.production_at(target).pending, ("infantry",))
        self.assertEqual(producing.available_production(target), (99, 1))
        self.assertEqual(producing.available_production(self.home), (1000, 10))
        self.assertFalse(producing.can_produce(self.home, "infantry"))
        ready = producing.next_round()
        self.assertFalse(ready.increases_at(target))
        self.assertFalse(ready.can_deploy(self.home, "infantry"))
        self.assertIn(2, ready.deployment_tiles(target, "infantry"))
        self.assertNotIn(3, ready.deployment_tiles(target, "infantry"))

    def test_attack_blocks_conquer_and_computer_units_claim_for_computer(self):
        attacked = self.world.update_unit(self.world.units[0].use_action("attack", 1))
        self.assertIs(attacked.conquer(self.target), attacked)
        self.assertFalse(attacked.movement_tiles(self.target))
        conquered = self.world.conquer(self.target)
        self.assertFalse(conquered.movement_tiles(self.target))
        moved = self.world.move(self.target, 2)
        self.assertFalse(moved.can_conquer(self.frontier))
        self.assertFalse(moved.units[0].can_use_action("attack", moved.round_number))
        computer = self.world.update_unit(MapUnit("infantry", 1, controller="computer"))
        captured = computer.conquer(self.target).next_round()
        self.assertIs(captured.owner(self.target), captured.players[1])
        self.assertFalse(captured.can_produce(self.target, "infantry"))

    def test_artillery_cannot_claim_and_neutral_land_keeps_resources(self):
        world = replace(self.world, units=(MapUnit("artillery", 1),))
        self.assertIsNone(world.units[0].secondary_action)
        self.assertIs(world.conquer(self.target), world)
        captured = self.world.conquer(self.target).next_round()
        self.assertEqual(
            captured.resources_at(self.target), self.world.resources_at(self.target)
        )
