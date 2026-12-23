"""Presentation must follow the simulation without changing player state."""

import unittest
from dataclasses import replace
from random import Random

from world.maps.display import Display, overlay, threats
from world.maps.generation import generate_world
from world.maps.terrain import LAND_ONLY
from world.maps.units import MapUnit
from world.screens.computer_turn import ComputerTurn
from world.screens.timeline import snapshot


class DisplayTests(unittest.TestCase):
    def setUp(self):
        self.world = generate_world(Random(25), map_type=LAND_ONLY, size=(28, 18))
        self.home = self.world.graph.index(self.world.active_player.start)

    def test_threat_includes_open_hexes_but_spent_units_cannot_attack(self):
        player, enemy = self.world.players
        origin = self.world.graph.neighbors[self.home][0]
        gun = MapUnit("artillery", origin, controller=enemy.player_id)
        target = MapUnit("tank", self.home, controller=player.player_id)
        world = replace(self.world, units=(gun, target))
        self.assertIn(self.home, threats(world))
        self.assertGreater(
            len(threats(world)), len(world.attack_tiles(world.tiles[origin]))
        )
        self.assertFalse(
            threats(replace(world, units=(replace(gun, last_moved_round=1), target)))
        )

    def test_repair_uses_real_health_gain(self):
        unit = MapUnit(
            "infantry",
            self.home,
            controller=self.world.active_player.player_id,
            health=90,
            recovery=("health",),
        )
        world = replace(self.world, units=(unit,))
        playback = ComputerTurn()
        playback.resolution(world, world.next_round())
        self.assertEqual(playback.steps[0].repairs, ((self.home, 10),))

    def test_replay_preserves_seats_and_free_resources(self):
        world = self.world
        before = snapshot(world)
        current = snapshot(world.produce(world.active_player.start, "infantry"))
        self.assertEqual(before[1][self.home], 1)
        self.assertEqual(before[2][0][5:], (1000, 1000, 1000, 10))
        self.assertEqual(current[2][0][5:], (0, 1000, 1000, 0))
        self.assertEqual(before, snapshot(world))
        self.assertNotEqual(
            Display(accessible=True).colors(world.players),
            Display().colors(world.players),
        )
        self.assertEqual(overlay(world, self.home, "Supply", set()), "#65acc9")
