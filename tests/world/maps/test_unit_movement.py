import unittest
from dataclasses import replace
from math import sqrt

from world.maps.graph import TileGraph
from world.maps.hexes import Tile, are_adjacent, hex_centers
from world.maps.model import Player, WorldState
from world.maps.units import MapUnit


class UnitMovementTests(unittest.TestCase):
    def test_graph_matches_ordered_neighbors_across_bucket_boundaries(self):
        tiles = [Tile(x - 5, y - 4, "Land") for x, y in hex_centers(7, 6)]
        graph = TileGraph(tiles)
        for index, tile in enumerate(tiles):
            expected = tuple(
                i for i, other in enumerate(tiles) if are_adjacent(tile, other)
            )
            self.assertEqual(graph.neighbors[index], expected)

    def test_map_graph_is_reused_by_orders_and_rebuilt_for_different_tiles(self):
        world = self.make_world("Land", "infantry")
        moved = world.move(world.tiles[0], 1)
        self.assertIs(moved.graph, world.graph)
        tiles = [*world.tiles, Tile(0, 5 * sqrt(3), "Land")]
        expanded = replace(world, tiles=tiles, provinces=())
        self.assertIsNot(expanded.graph, world.graph)
        self.assertEqual(expanded.graph.neighbors[-1], (4,))

    def test_tanks_can_move_two_hexes_but_only_attack_adjacent_enemies(self):
        world = self.make_world(
            "Land", "tank", MapUnit("infantry", 2, controller="computer")
        )
        self.assertFalse(world.attack_tiles(world.tiles[0]))
        world = world.move(world.tiles[0], 1).next_round()
        self.assertEqual(world.attack_tiles(world.tiles[1]), {2})

    def test_depleted_artillery_can_move_but_cannot_fire(self):
        world = self.make_world(
            "Land", "artillery", MapUnit("infantry", 2, controller="computer")
        )
        world = world.update_unit(replace(world.units[0], attack=0))
        origin = world.tiles[0]
        self.assertFalse(world.attack_tiles(origin))
        unchanged, exchange = world.attack(origin, 2, 0.0)
        self.assertIsNone(exchange)
        self.assertIs(unchanged, world)
        self.assertIn(1, world.movement_tiles(origin))

    def test_close_range_kill_keeps_attacker_on_original_tile(self):
        world = self.make_world(
            "Land", "infantry", MapUnit("infantry", 1, health=1, controller="computer")
        )
        origin, target = world.tiles[:2]
        fired, _ = world.attack(origin, 1, 0.0)
        self.assertIsNone(fired.unit_at(target))
        attacker = fired.unit_at(origin)
        self.assertIsNotNone(attacker)
        self.assertEqual(
            attacker.last_moved_round, world.unit_at(origin).last_moved_round
        )
        self.assertFalse(fired.movement_tiles(origin))

    def test_artillery_fires_over_friendly_units_without_advancing(self):
        world = self.make_world(
            "Land",
            "artillery",
            MapUnit("infantry", 1),
            MapUnit("infantry", 2, health=20, controller="computer"),
            MapUnit("infantry", 3, controller="computer"),
        )
        origin = world.tiles[0]
        self.assertEqual(world.attack_tiles(origin), {2})
        fired, exchange = world.attack(origin, 2, 0.0)
        self.assertEqual((exchange.attacker_damage, exchange.defender_damage), (0, 20))
        self.assertIsNone(fired.unit_at(world.tiles[2]))
        self.assertEqual(fired.unit_at(origin).health, 60)
        self.assertEqual(fired.unit_at(origin).attack, 70)
        self.assertEqual(fired.movement_tiles(origin), set())
        self.assertEqual(fired.attack_tiles(origin), set())

    def make_world(self, terrain, kind, *other_units, barrier=None):
        tiles = [
            Tile(0, index * sqrt(3), "Land" if index == barrier else terrain)
            for index in range(5)
        ]
        human = Player(
            "Player", "human", "#d64545", Tile(-3, 0, "Land"), "Home", "human"
        )
        computer = Player(
            "Computer", "computer", "#348ce0", Tile(3, 0, "Land"), "Enemy", "computer"
        )
        return WorldState(
            tiles, (human, computer), units=(MapUnit(kind, 0), *other_units)
        )

    def test_equal_tiles_resolve_the_same_units_and_capitals(self):
        world = self.make_world("Land", "infantry")
        world = replace(
            world,
            players=(replace(world.players[0], start=world.tiles[0]), world.players[1]),
            provinces=(),
        )
        origin = replace(world.tiles[0])
        self.assertIs(world.unit_at(origin), world.units[0])
        self.assertIs(
            world.capital_player(replace(world.players[0].start)), world.players[0]
        )
        moved = world.move(origin, 1)
        self.assertIsNone(moved.unit_at(world.tiles[0]))
        self.assertEqual(moved.units[0].tile_index, 1)

    def test_transport_can_land_from_an_equal_tile(self):
        world = self.make_world("Sea", "transport", barrier=1)
        landed = world.land_fleet(replace(world.tiles[0]), 1)
        self.assertEqual(landed.units[0].kind, "infantry")
        self.assertEqual(landed.units[0].tile_index, 1)

    def test_copied_tile_cannot_bypass_enemy_occupation(self):
        world = self.make_world("Land", "infantry")
        tile = world.tiles[0]
        province = replace(world.province_at(tile), owner_id="computer")
        occupied = world.with_province(tile, province)
        self.assertFalse(occupied.can_manage(tile))
        self.assertFalse(occupied.can_manage(replace(tile)))

    def test_land_moves_one_hex_once_per_round(self):
        world = self.make_world("Land", "infantry")
        self.assertEqual(world.movement_tiles(world.tiles[0]), {1})
        self.assertIs(world.move(world.tiles[0], 2), world)
        moved = world.move(world.tiles[0], 1)
        self.assertEqual(moved.units[0], MapUnit("infantry", 1, 1, defence=50))
        self.assertIs(moved.move(world.tiles[1], 2), moved)
        self.assertIn(2, moved.next_round().movement_tiles(world.tiles[1]))

    def test_fleet_moves_up_to_three_sea_hexes_and_cannot_pass_obstacles(self):
        world = self.make_world("Sea", "transport")
        self.assertEqual(world.movement_tiles(world.tiles[0]), {1, 2, 3})
        moved = world.move(world.tiles[0], 3)
        self.assertEqual(moved.units[0], MapUnit("transport", 3, 1, defence=15))
        self.assertIs(moved.move(world.tiles[3], 4), moved)
        blocked = self.make_world("Sea", "transport", MapUnit("transport", 2))
        self.assertEqual(blocked.movement_tiles(blocked.tiles[0]), {1})
        land_barrier = self.make_world("Sea", "transport", barrier=2)
        self.assertEqual(land_barrier.movement_tiles(land_barrier.tiles[0]), {1})

    def test_attack_spends_strength_and_resupply_restores_it_next_round(self):
        world = self.make_world(
            "Land", "infantry", MapUnit("infantry", 1, controller="computer")
        )
        origin, target = world.tiles[:2]
        world = world.with_province(
            origin, replace(world.province_at(origin), owner_id="human")
        )
        self.assertIs(world.delete_unit(target), world)
        for roll in (0.0, 1.0):
            fought, _ = world.attack(origin, 1, roll)
            self.assertEqual(fought.unit_at(origin).attack, 40)
            self.assertEqual(fought.unit_at(target).attack, 50)
            self.assertFalse(fought.unit_at(origin).can_recover("attack", 1))
            ready = fought.next_round()
            queued = ready.unit_at(origin).queue_recovery("attack", ready.round_number)
            self.assertEqual(
                ready.update_unit(queued).next_round().unit_at(origin).attack, 50
            )

    def test_move_defence_loss_and_delayed_entrenchment(self):
        world = self.make_world("Land", "infantry")
        moved = world.move(world.tiles[0], 1)
        unit = moved.units[0]
        self.assertEqual(unit.defence, 50)
        self.assertIs(unit.queue_recovery("defence", moved.round_number), unit)
        ready = moved.next_round()
        unit = ready.units[0].queue_recovery("defence", ready.round_number)
        self.assertEqual(unit.defence, 50)
        self.assertFalse(ready.update_unit(unit).movement_tiles(ready.tiles[1]))
        advanced = ready.update_unit(unit).next_round()
        self.assertEqual(advanced.units[0].defence, 70)
        self.assertEqual(advanced.units[0].recovery, ())
        self.assertTrue(advanced.units[0].entrenched)
        relocated = advanced.move(world.tiles[1], 2)
        self.assertFalse(relocated.units[0].entrenched)
        moved_again = relocated.next_round()
        self.assertEqual(moved_again.move(world.tiles[2], 3).units[0].defence, 0)

    def test_recovery_and_tactical_orders_share_one_decision(self):
        unit = MapUnit("infantry", 0, health=80, attack=20, defence=50)
        stats = ("health", "attack", "defence")
        for stat in stats:
            queued = unit.queue_recovery(stat, 1)
            self.assertEqual(queued.recovery, (stat,))
            self.assertFalse(queued.can_move(1))
            for other in stats:
                self.assertIs(queued.queue_recovery(other, 1), queued)
            for action in ("attack", "conquer"):
                self.assertIs(queued.use_action(action, 1), queued)
                spent = unit.use_action(action, 1)
                self.assertIs(spent.queue_recovery(stat, 1), spent)
            recovered = queued.recover(1)
            self.assertTrue(recovered.can_move(2))
            self.assertTrue(recovered.can_recover(stat, 2))

    def test_repair_resupply_and_entrenchment_stop_at_full(self):
        unit = MapUnit("infantry", 0, health=95, attack=46, defence=99)
        for stat in ("health", "attack", "defence"):
            recovered = unit.queue_recovery(stat, 1).recover(1)
            self.assertEqual(getattr(recovered, stat), unit.stat_limit(stat))
            self.assertFalse(recovered.can_recover(stat, 2))

    def test_fleet_recovers_defence_only_after_a_round_without_movement(self):
        world = self.make_world("Sea", "transport")
        moved = world.move(world.tiles[0], 1)
        fleet = moved.units[0]
        self.assertIs(fleet.queue_recovery("defence", moved.round_number), fleet)
        after_movement_round = moved.next_round()
        self.assertEqual(after_movement_round.units[0].defence, 15)
        self.assertEqual(after_movement_round.next_round().units[0].defence, 25)
        near_full = MapUnit("transport", 0, defence=25)
        self.assertEqual(near_full.recover(1).defence, 30)

    def test_attack_and_conquer_share_a_round_action(self):
        land = MapUnit("infantry", 0)
        used = (
            land.use_action("attack", 1)
            .use_action("conquer", 1)
            .use_action("rename", 1)
        )
        for action in ("attack", "conquer", "rename"):
            self.assertIs(used.use_action(action, 1), used)
            self.assertTrue(used.recover(1).can_use_action(action, 1))
        self.assertEqual(used.used_actions, ("attack", "rename"))
        self.assertFalse(land.use_action("conquer", 1).can_use_action("attack", 1))
        self.assertEqual(
            (used.health, used.attack, used.defence, used.tile_index),
            (100, 50, 100, 0),
        )
        fleet = MapUnit("transport", 0)
        self.assertIs(land.use_action("deploy", 1), land)
        self.assertIs(fleet.use_action("conquer", 1), fleet)
        self.assertFalse(fleet.use_action("deploy", 1).can_use_action("deploy", 1))
        self.assertFalse(fleet.use_action("attack", 1).can_use_action("attack", 1))

    def test_orders_are_unavailable_during_deployment_round(self):
        for kind, secondary in (("infantry", "conquer"), ("transport", "deploy")):
            with self.subTest(kind=kind):
                unit = MapUnit(kind, 0, deployed_round=3)
                self.assertTrue(unit.can_use_action("rename", 3))
                for order in ("attack", secondary):
                    self.assertFalse(unit.can_use_action(order, 3))
                    self.assertIs(unit.use_action(order, 3), unit)
                    self.assertTrue(unit.can_use_action(order, 4))

    def test_delete_remains_available_after_movement_orders_and_recovery(self):
        for kind, terrain in (("infantry", "Land"), ("transport", "Sea")):
            with self.subTest(kind=kind):
                world = self.make_world(terrain, kind)
                tile = world.tiles[0]
                moved = world.move(tile, 1)
                self.assertFalse(moved.delete_unit(world.tiles[1]).units)
                damaged = replace(world.units[0], health=10)
                resting = damaged.queue_recovery("health", world.round_number)
                self.assertFalse(world.update_unit(resting).delete_unit(tile).units)
                for action in ("attack", world.units[0].secondary_action):
                    spent = world.update_unit(world.units[0].use_action(action, 1))
                    self.assertFalse(spent.delete_unit(tile).units)
                    self.assertFalse(spent.next_round().delete_unit(tile).units)
