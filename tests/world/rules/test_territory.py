import unittest
from dataclasses import replace
from math import sqrt

from world.capitals.resources import CapitalResources
from world.maps.hexes import Tile
from world.maps.model import Player, WorldState
from world.maps.production import Production
from world.maps.units import MapUnit


class TerritoryTests(unittest.TestCase):
    def setUp(self):
        tiles = [Tile(0, i * sqrt(3), "Land") for i in range(7)]
        players = (
            Player("Ada", "human", "#d64545", tiles[0], "Home", "human"),
            Player("Grace", "computer", "#348ce0", tiles[3], "Harbor", "computer"),
            Player("Lin", "computer", "#348900", tiles[6], "Haven", "player-3"),
        )
        self.home, self.frontier, self.target, self.capital, *_ = tiles
        self.world = WorldState(tiles, players, first_seat=0)
        self.world = self.world.with_province(
            self.target,
            replace(
                self.world.province_at(self.target),
                owner_id="computer",
                resources=CapitalResources(),
                production=Production(
                    pending=("infantry",),
                    ready=("infantry",),
                ),
            ),
        )

    def test_enemy_conquest_transfers_economy_and_recalculates_capacity(self):
        guard = MapUnit("infantry", 1, controller="computer")
        world = replace(self.world, units=(MapUnit("infantry", 2), guard))
        self.assertFalse(world.can_produce(self.target, "infantry"))
        self.assertFalse(world.can_deploy(self.target, "infantry"))
        self.assertIs(world.increase_resource("food", self.target), world)
        queued = world.conquer(self.target)
        self.assertEqual(queued.pending_conquests, ((2, "human"),))
        self.assertFalse(queued.delete_unit(self.target).pending_conquests)
        self.assertEqual(queued.owner(self.target).player_id, "computer")
        captured = queued.next_round()
        self.assertEqual(captured.owner(self.target).player_id, "human")
        self.assertEqual(
            captured.resources_at(self.target), CapitalResources(900, 1000, 900, 8)
        )
        self.assertEqual(captured.production_at(self.target), Production())
        self.assertEqual(captured.unit_limit(captured.players[0]), 2)
        self.assertEqual(captured.unit_limit(captured.players[1]), 1)
        self.assertIn(guard, captured.units)
        self.assertFalse(captured.can_produce(self.target, "infantry"))

    def test_killing_conqueror_cancels_the_order(self):
        world = replace(
            self.world,
            units=(
                MapUnit("infantry", 2, health=1, defence=0),
                MapUnit("tank", 1, controller="computer"),
            ),
        ).conquer(self.target)
        counterattack, exchange = world.attack(self.frontier, 2, 0)
        self.assertTrue(exchange.attacker_won)
        self.assertFalse(counterattack.pending_conquests)
        self.assertEqual(counterattack.statistics[0].units_lost, 1)
        self.assertEqual(counterattack.statistics[1].units_destroyed, 1)
        self.assertEqual(
            counterattack.next_round().owner(self.target).player_id, "computer"
        )

    def test_replacement_occupant_does_not_inherit_the_order(self):
        world = replace(self.world, units=(MapUnit("infantry", 2),)).conquer(
            self.target
        )
        replacement = replace(world, units=(MapUnit("tank", 2),))
        self.assertEqual(
            replacement.next_round().owner(self.target).player_id, "computer"
        )

    def test_capitulation_clears_remaining_provinces_and_skips_seat(self):
        world = replace(
            self.world,
            units=(
                MapUnit("infantry", 3),
                MapUnit("tank", 4, controller="computer"),
            ),
        ).conquer(self.capital)
        resolved = world.next_round()
        self.assertTrue(resolved.players[1].eliminated)
        self.assertEqual(resolved.turn_order(), (0, 2))
        self.assertEqual(resolved.owner(self.capital).player_id, "human")
        self.assertIsNone(resolved.capital_player(self.capital))
        self.assertIsNone(resolved.owner(self.target))
        self.assertEqual(resolved.production_at(self.target), Production())
        self.assertEqual([unit.controller for unit in resolved.units], ["human"])
        self.assertEqual(resolved.statistics[1].units_lost, 1)
        self.assertEqual(resolved.statistics[0].units_destroyed, 0)
        self.assertIsNone(resolved.result)

    def test_spectator_advances_one_round(self):
        world = replace(self.world, units=(MapUnit("tank", 0, controller="computer"),))
        world = world.conquer(self.home).next_round()
        self.assertFalse(world.human_seats)
        self.assertFalse(world.can_issue_orders)
        following = world.next_turn()
        self.assertEqual(following.round_number, world.round_number + 1)

    def test_simultaneous_capital_captures_eliminate_both_before_victory(self):
        world = WorldState(
            self.world.tiles,
            self.world.players[:2],
            units=(
                MapUnit("infantry", 3),
                MapUnit("tank", 0, controller="computer"),
            ),
        )
        for first, second in ((self.home, self.capital), (self.capital, self.home)):
            with self.subTest(first=first):
                finished = world.conquer(first).conquer(second).next_round()
                self.assertIsNone(finished.result.winner_id)
                self.assertTrue(all(player.eliminated for player in finished.players))
                self.assertFalse(finished.units)
                self.assertIsNone(finished.owner(first))
                self.assertIs(finished.next_turn(), finished)

    def test_final_capture_sets_winner_and_stops_orders(self):
        world = WorldState(
            self.world.tiles, self.world.players[:2], units=(MapUnit("infantry", 3),)
        )
        finished = world.conquer(self.capital).next_round()
        self.assertEqual(finished.result.winner_id, "human")
        self.assertEqual(finished.result.round_number, world.round_number)
        self.assertIs(finished.produce(self.home, "infantry"), finished)
        self.assertIs(finished.increase_resource("food", self.home), finished)
        self.assertFalse(finished.movement_tiles(self.capital))
