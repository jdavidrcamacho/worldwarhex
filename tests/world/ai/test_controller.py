import unittest
from dataclasses import replace
from math import sqrt
from random import Random

from world.ai.controller import play_computer_turns
from world.maps.generation import generate_world
from world.maps.hexes import Tile
from world.maps.model import Player, WorldState
from world.maps.player_setup import PlayerSetup
from world.maps.terrain import LAND_ONLY
from world.maps.units import MapUnit


class ComputerTurnTests(unittest.TestCase):
    def test_computers_produce_deploy_and_expand_after_local_turns(self):
        roster = (
            PlayerSetup("Ada", "Red"),
            PlayerSetup("Computer", "Blue", "computer"),
            PlayerSetup("Grace", "Green"),
        )
        world = generate_world(Random(42), roster=roster, map_type=LAND_ONLY)
        home = world.players[1].start
        second_human = world.next_turn()
        self.assertEqual(second_human.active_player.name, "Grace")
        self.assertFalse(second_human.production_at(home).ready)
        ready = second_human.next_turn()
        self.assertEqual(ready.production_at(home).ready, ("infantry",))
        self.assertEqual(ready.players[1].resources.food, 1001)
        self.assertEqual(ready.players[0].resources.food, 1000)
        deployed = ready.next_turn().next_turn()
        self.assertEqual(len(deployed.units), 1)
        self.assertEqual(deployed.units[0].controller, "computer")
        expanded = deployed.next_turn().next_turn()
        self.assertGreater(len(expanded.players[1].controlled_tiles), 1)

    def test_computer_attacks_only_when_odds_and_health_allow_it(self):
        human_home = Tile(-6, 0, "Land")
        computer_home = Tile(6, 0, "Land")
        source = Tile(0, 0, "Land")
        target = Tile(0, sqrt(3), "Land")
        players = (
            Player(
                "Human", "human", "#d64545", human_home, "Home", claimed_tiles=(target,)
            ),
            Player(
                "Computer",
                "computer",
                "#348ce0",
                computer_home,
                "Enemy",
                claimed_tiles=(source,),
            ),
        )
        attacker = MapUnit("tank", 2, controller="computer")
        defender = MapUnit("infantry", 3, health=45, defence=0)
        world = WorldState(
            [human_home, computer_home, source, target],
            players,
            units=(attacker, defender),
        )
        fought = play_computer_turns(world, roll=lambda: 0.0)
        self.assertEqual(fought.unit_at(target).health, 10)
        self.assertIn("attack", fought.unit_at(source).used_actions)
        fragile = world.update_unit(replace(attacker, health=10))
        rested = play_computer_turns(
            fragile, roll=lambda: self.fail("Fragile unit attacked")
        )
        self.assertEqual(rested.unit_at(target).health, 45)
        self.assertIn("health", rested.unit_at(source).recovery)
