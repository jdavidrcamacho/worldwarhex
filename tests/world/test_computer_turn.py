"""Computer playback should reflect the simulation and show the entire map."""

import unittest
from dataclasses import replace
from random import Random
from unittest.mock import Mock

from world.maps.generation import generate_world
from world.maps.player_setup import PlayerSetup
from world.maps.terrain import LAND_ONLY
from world.maps.units import MapUnit
from world.screens.computer_turn import ComputerTurn, movement_path


class ComputerTurnTests(unittest.TestCase):
    def setUp(self):
        roster = tuple(PlayerSetup(c, c, "computer") for c in ("Red", "Blue"))
        self.world = generate_world(
            Random(0), roster=roster, map_type=LAND_ONLY, size=(28, 18)
        )

    def test_playback_speed_changes_during_movement(self):
        playback = ComputerTurn()
        playback.canvas = Mock()
        playback._move([(0, 0), (16, 0)])
        for speed, delay in ((1, 19), (2, 10), (4, 5)):
            playback.speed = speed
            _, tick, frame = playback.canvas.after.call_args.args
            tick(frame)
            self.assertEqual(playback.canvas.after.call_args.args[0], delay)

    def test_spectator_sees_claim_move_and_transfer_in_order(self):
        red, blue = self.world.players
        origin = self.world.graph.index(red.start)
        claim = self.world.graph.neighbors[origin][0]
        world = replace(
            self.world,
            units=(
                MapUnit("infantry", origin, controller=red.player_id),
                MapUnit("infantry", claim, controller=red.player_id),
            ),
        )
        playback = ComputerTurn()
        end = world.next_turn(on_action=playback.action, on_round=playback.resolution)
        self.assertEqual(end, world.next_turn())
        opening, order, move, second, result = playback.steps
        self.assertEqual((opening.player, second.player), (red, blue))
        self.assertEqual(order.world.pending_conquests, ((claim, red.player_id),))
        self.assertEqual(move.source, origin)
        self.assertIn(move.target, world.graph.neighbors[origin])
        self.assertEqual(result.captures, (claim,))
        self.assertEqual(result.world.owner(world.tiles[claim]), red)
        self.assertEqual(result.world, end)

    def test_human_sees_distant_computer_moves_and_claims(self):
        red, blue = self.world.players
        origin = self.world.graph.index(blue.start)
        claim = self.world.graph.neighbors[origin][0]
        world = replace(
            self.world,
            players=(replace(red, controller="human"), blue),
            units=(
                MapUnit("infantry", origin, controller=blue.player_id),
                MapUnit("infantry", claim, controller=blue.player_id),
            ),
        )
        playback = ComputerTurn()
        world.next_turn(on_action=playback.action, on_round=playback.resolution)
        opening, order, move, result = playback.steps
        self.assertEqual(opening.player, blue)
        self.assertEqual((order.source, order.target), (claim, claim))
        self.assertEqual(move.source, origin)
        self.assertIn(move.target, world.graph.neighbors[origin])
        self.assertEqual(result.captures, (claim,))

    def test_route_uses_passable_hexes(self):
        tiles = self.world.tiles.copy()
        for i in (150, 151, 152):
            tiles[i] = replace(tiles[i], feature=None)
        world = replace(self.world, tiles=tiles)
        self.assertEqual(movement_path(world, 150, 152), [150, 151, 152])
