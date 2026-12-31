"""Small tactical positions with fixed combat rolls and legal hex adjacency."""

import unittest
from dataclasses import replace
from math import sqrt

from world.ai.economy import manage_economy
from world.ai.military import manage_military
from world.ai.territory import approach
from world.capitals.resources import CapitalResources
from world.maps.hexes import Tile
from world.maps.model import Player, WorldState
from world.maps.units import MapUnit


def position(points, units, owned=(), style="balanced"):
    """Build an axial map with the computer capital first and opponent last."""
    tiles = [Tile(1.5 * q, sqrt(3) * (r + q / 2), "Land") for q, r in points]
    players = (
        Player("AI", "computer", "#348ce0", tiles[0], "Base", "ai", personality=style),
        Player("Human", "human", "#d64545", tiles[-1], "Home", "human"),
    )
    world = WorldState(tiles, players, units=units)
    for i in owned:
        world = world.with_province(
            tiles[i], replace(world.provinces[i], owner_id="ai")
        )
    return world


def computer(i, kind="infantry", **stats):
    return MapUnit(kind, i, controller="ai", **stats)


class TacticalTests(unittest.TestCase):
    def play(self, world):
        self.steps = []

        def observe(snapshot, key, source, target, exchange):
            if source is not None:
                self.steps.append((source, target, exchange))

        return manage_military(world, "ai", lambda: 0.0, on_action=observe)

    def test_withdraw_and_replace_without_extra_actions(self):
        world = position(
            [(0, 0), (0, 1), (1, 0), (0, 2), (0, 3)],
            (computer(2), computer(1, health=29), MapUnit("infantry", 3)),
            (1, 2),
        )
        after = self.play(world)
        self.assertEqual(self.steps, [(1, 0, None), (2, 1, None)])
        self.assertEqual(after.unit_at(world.tiles[0]).health, 29)
        self.assertEqual(after.unit_at(world.tiles[1]).health, 100)
        self.assertTrue(all(not u.can_move(1) for u in after.units[:2]))
        rested = self.play(after.next_round())
        self.assertEqual(rested.unit_at(world.tiles[0]).recovery, ("health",))

    def test_computer_fires_across_the_coast_in_both_directions(self):
        for kind, target, sea in (
            ("artillery", "destroyer", 3),
            ("destroyer", "infantry", 1),
        ):
            world = position(
                [(0, i) for i in range(5)],
                (computer(1, kind), MapUnit(target, 3)),
            )
            tiles = list(world.tiles)
            tiles[sea] = replace(tiles[sea], terrain="Sea")
            world = WorldState(tiles, world.players, units=world.units)
            if kind == "artillery":
                world = world.with_province(
                    tiles[1], replace(world.provinces[1], owner_id="ai")
                )
            self.play(world)
            self.assertEqual([(a, b) for a, b, _ in self.steps], [(1, 3)])
            self.assertTrue(self.steps[0][2].indirect)

    def test_battery_softens_target_before_tank_attack(self):
        world = position(
            [(0, i) for i in range(5)],
            (computer(2, "tank"), computer(1, "artillery"), MapUnit("infantry", 3)),
            (1, 2),
        )
        self.play(world)
        self.assertEqual([(a, b) for a, b, _ in self.steps], [(1, 3), (2, 3)])
        self.assertTrue(self.steps[0][2].indirect)
        self.assertFalse(self.steps[1][2].indirect)

    def test_healthy_reserve_flanks_before_frontline_attack(self):
        world = position(
            [(3, 0), (2, 0), (1, 0), (0, 0), (0, 1), (0, -1)],
            (computer(4, "tank"), computer(1), MapUnit("infantry", 3, health=45)),
            (1, 2, 4),
        )
        after = self.play(world)
        self.assertEqual([(a, b) for a, b, _ in self.steps], [(1, 2), (4, 3)])
        self.assertEqual(after.unit_at(world.tiles[2]).last_moved_round, 1)
        self.assertEqual(after.unit_at(world.tiles[4]).used_actions, ("attack",))

    def test_threatened_capital_retains_guard_and_counters_invader(self):
        points = [(0, i) for i in range(5)]
        world = position(
            points, (computer(0, defence=50), MapUnit("infantry", 2)), (1,)
        )
        after = self.play(world)
        self.assertEqual(after.units[0].recovery, ("defence",))
        occupied = position(points, (computer(1), MapUnit("tank", 0, health=5)), (1,))
        liberated = self.play(occupied.conquer(occupied.tiles[0]))
        self.assertFalse(liberated.pending_conquests)
        self.assertIsNone(liberated.unit_at(occupied.tiles[0]))

    def test_route_search_keeps_distant_goals_and_prefers_nearer_ties(self):
        world = position([(0, i) for i in range(7)], (computer(2),), (1, 2, 3))
        unit = world.units[0]
        moves = world.movement_tiles(world.tiles[2])
        self.assertEqual(approach(world, unit, moves, {1: 1, 6: 5}), 3)
        self.assertEqual(approach(world, unit, moves, {1: 1, 6: 4}), 1)
        self.assertEqual(approach(world, unit, moves, {}), 2)

    def test_infantry_prefers_cover_but_avoids_isolation(self):
        world = position([(0, 0), (0, 1), (1, 0), (1, 1), (1, 2)], (computer(2),))
        tiles = world.tiles.copy()
        tiles[3] = replace(tiles[3], feature="Mountain")
        world = replace(world, tiles=tiles)

        def pick(w):
            return approach(w, w.units[0], {1, 3}, {1: 1, 3: 1})

        self.assertEqual(pick(world), 1)
        supplied = world.with_province(
            tiles[2], replace(world.provinces[2], owner_id="ai")
        )
        self.assertEqual(pick(supplied), 3)

    def test_aggressive_accepts_risk_that_defensive_declines(self):
        for style, expected in (("aggressive", True), ("defensive", False)):
            world = position(
                [(0, i) for i in range(5)],
                (computer(2, "tank"), MapUnit("infantry", 3)),
                (2,),
                style,
            )
            after = self.play(world)
            self.assertEqual("attack" in after.units[0].used_actions, expected)

    def test_opening_industry_preserves_first_infantry(self):
        for style, orders, capacity in (
            ("balanced", ("infantry",), (0, 0)),
            ("industrial", ("infantry",), (0, 0)),
        ):
            world = position([(0, i) for i in range(5)], (), style=style)
            after = manage_economy(world, "ai")
            home = world.tiles[0]
            self.assertEqual(after.production_at(home).pending, orders)
            self.assertEqual(after.available_production(home), capacity)

    def test_industrial_spreads_factory_investment_under_same_budget(self):
        for style, factories in (("balanced", 0), ("industrial", 2)):
            world = position([(0, i) for i in range(5)], (), (1, 2, 3), style)
            # Each industrial site has workers but needs energy and factories.
            for i in (1, 2, 3):
                world = world.with_province(
                    world.tiles[i],
                    replace(
                        world.provinces[i], resources=CapitalResources(300, 300, 0, 0)
                    ),
                )
            after = manage_economy(replace(world, round_number=2), "ai")
            self.assertEqual(after.provinces[2].resources.factories, factories)
            self.assertEqual(after.remaining_increases("ai"), 0)

    def test_artillery_seeks_range_two_and_ignores_empty_claims(self):
        gun = computer(0, "artillery")
        points = [(i, 0) for i in range(4)]
        empty = position(points, (gun,))
        self.assertEqual(approach(empty, gun, {1}, {1: 20}), 0)
        enemy = MapUnit("infantry", 3, controller="human")
        front = position(points, (gun, enemy))
        self.assertEqual(approach(front, gun, {1}, {1: 20}), 1)
        close = position(points, (gun, replace(enemy, tile_index=2)))
        self.assertEqual(approach(close, gun, {1}, {1: 20}), 0)

    def test_movement_cache_tracks_occupied_and_vacated_targets(self):
        mover = computer(0)
        ally = computer(2, "tank")
        world = position([(0, i) for i in range(5)], (mover, ally))
        cache = {}
        self.assertEqual(approach(world, mover, {1}, {2: 8}, position_cache=cache), 0)
        moved = world.move(world.tiles[2], 3)
        self.assertEqual(approach(moved, mover, {1}, {2: 8}, position_cache=cache), 1)
        self.assertIs(world.unit_at(world.tiles[2]), ally)
        self.assertIsNone(moved.unit_at(moved.tiles[2]))
