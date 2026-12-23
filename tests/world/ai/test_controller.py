import unittest
from dataclasses import replace
from math import sqrt
from random import Random

from world.ai.controller import play_computer_turn
from world.capitals.resources import CapitalResources
from world.maps.generation import generate_world
from world.maps.hexes import Tile
from world.maps.model import Player, WorldState
from world.maps.player_setup import PlayerSetup
from world.maps.production import Production
from world.maps.terrain import ARCHIPELAGO, LAND_ONLY
from world.maps.units import MapUnit


class ComputerTurnTests(unittest.TestCase):
    def test_island_computers_expand_beyond_their_starting_islands(self):
        roster = tuple(PlayerSetup(c, c, "computer") for c in ("Red", "Blue"))
        world = generate_world(
            Random(0), roster=roster, map_type=ARCHIPELAGO, size=(28, 18)
        )
        turns = []
        world = world.next_turn(
            on_turn=lambda number, player: turns.append((number, player.name))
        )
        self.assertEqual(turns, [(1, "Red"), (1, "Blue")])
        for player in world.players:
            self.assertTrue(world.supports_unit(player.start, "transport"))
            self.assertEqual(world.production_at(player.start).ready, ("infantry",))
        world = world.next_turn().next_turn()
        self.assertEqual(
            [len(world.controlled_tiles(p)) for p in world.players], [2, 2]
        )
        # Each starting island has nine land hexes.
        for _ in range(110):
            world = world.next_turn()
            if any(len(world.controlled_tiles(p)) > 9 for p in world.players):
                break
        self.assertTrue(any(len(world.controlled_tiles(p)) > 9 for p in world.players))

    def test_full_island_replaces_one_stranded_reserve_with_a_transport(self):
        tiles = [
            Tile(0, i * sqrt(3), terrain)
            for i, terrain in enumerate(("Land", "Sea", "Land"))
        ]
        players = (
            Player("Human", "human", "#d64545", tiles[2], "Home", "human"),
            Player("AI", "computer", "#348ce0", tiles[0], "Base", "computer"),
        )
        world = WorldState(tiles, players)
        port = tiles[0]
        world = world.with_production(port, Production(ready=("infantry",)))
        waiting = play_computer_turn(world, "computer")
        self.assertEqual(waiting.production_at(port), world.production_at(port))
        world = world.with_province(
            port,
            replace(
                world.province_at(port),
                resources=CapitalResources(1000, 1000, 2000, 20),
            ),
        )
        updated = play_computer_turn(world, "computer")
        self.assertEqual(
            updated.production_at(port),
            Production(pending=("transport",)),
        )
        self.assertEqual(updated.unit_count(players[1]), 1)

    def test_industry_receives_increases_before_less_developed_provinces(self):
        tiles = [Tile(0, i * sqrt(3), "Land") for i in range(5)]
        players = (
            Player("Human", "human", "#d64545", tiles[4], "Home", "human"),
            Player("AI", "computer", "#348ce0", tiles[0], "Base", "computer"),
        )
        world = WorldState(tiles, players, units=(MapUnit("infantry", 4),))
        for i in range(4):
            resources = (
                CapitalResources(500, 500, 2300, 23) if i == 3 else CapitalResources()
            )
            world = world.with_province(
                tiles[i],
                replace(world.provinces[i], owner_id="computer", resources=resources),
            )
        updated = play_computer_turn(world, "computer")
        self.assertEqual(updated.resources_at(tiles[3]).factories, 25)
        self.assertEqual(updated.production_at(tiles[3]).pending, ("tank",))

    def test_computer_counts_artillery_orders_across_provinces(self):
        tiles = [Tile(0, i * sqrt(3), "Land") for i in range(4)]
        tiles.extend(Tile(0, -i * sqrt(3), "Land") for i in (1, 2))
        players = (
            Player("Human", "human", "#d64545", tiles[3], "Home", "human"),
            Player("AI", "computer", "#348ce0", tiles[0], "Base", "computer"),
        )
        world = WorldState(
            tiles,
            players,
            units=(
                MapUnit("infantry", 0, controller="computer"),
                MapUnit("infantry", 1, controller="computer"),
                MapUnit("infantry", 2),
            ),
        )
        for tile in tiles[4:]:
            world = world.with_province(
                tile, replace(world.province_at(tile), owner_id="computer")
            )
        for tile in tiles[:2]:
            world = world.with_province(
                tile,
                replace(
                    world.province_at(tile),
                    owner_id="computer",
                    resources=CapitalResources(1000, 1000, 5000, 50),
                ),
            )
        updated = play_computer_turn(world, "computer")
        orders = [updated.production_at(tile).pending for tile in tiles[:2]]
        self.assertCountEqual(orders, [("artillery",), ("tank",)])

    def test_computer_production_responds_to_local_threats(self):
        for threat, terrain, expected in (
            ("infantry", "Land", "tank"),
            ("artillery", "Land", "tank"),
            ("destroyer", "Sea", "destroyer"),
        ):
            with self.subTest(threat=threat):
                tiles = [
                    Tile(0, 0, "Land"),
                    Tile(0, sqrt(3), terrain),
                    Tile(0, 3 * sqrt(3), "Land"),
                ]
                players = (
                    Player("Human", "human", "#d64545", tiles[2], "Home", "human"),
                    Player("AI", "computer", "#348ce0", tiles[0], "Base", "computer"),
                )
                world = WorldState(tiles, players, units=(MapUnit(threat, 1),))
                world = world.with_province(
                    tiles[0],
                    replace(
                        world.province_at(tiles[0]),
                        resources=CapitalResources(1000, 1000, 5000, 50),
                    ),
                )
                updated = play_computer_turn(world, "computer")
                self.assertEqual(updated.production_at(tiles[0]).pending, (expected,))

    def test_computer_advances_on_defended_capital_and_unblocks_trailing_unit(self):
        tiles = [Tile(0, i * sqrt(3), "Land") for i in range(5)]
        players = (
            Player("Human", "human", "#d64545", tiles[4], "Home", "human"),
            Player("AI", "computer", "#348ce0", tiles[0], "Base", "computer"),
        )
        units = (
            MapUnit("infantry", 0, controller="computer"),
            MapUnit("infantry", 1, controller="computer"),
            MapUnit("infantry", 4),
        )
        world = WorldState(tiles, players, units=units)
        for tile in tiles[1:4]:
            world = world.with_province(
                tile, replace(world.province_at(tile), owner_id="computer")
            )
        updated = play_computer_turn(world, "computer")
        self.assertEqual([unit.tile_index for unit in updated.units], [1, 2, 4])

    def test_computers_produce_deploy_and_expand_in_turn_order(self):
        roster = (
            PlayerSetup("Ada", "Red"),
            PlayerSetup("Computer", "Blue", "computer"),
            PlayerSetup("Grace", "Green"),
        )
        world = generate_world(Random(42), roster=roster, map_type=LAND_ONLY)
        home = world.players[1].start
        second_human = world.next_turn()
        self.assertEqual(second_human.active_player.name, "Grace")
        self.assertEqual(second_human.production_at(home).pending, ("infantry",))
        ready = second_human.next_turn()
        self.assertEqual(ready.production_at(home).ready, ("infantry",))
        self.assertEqual(ready.resources_at(ready.players[1].start).food, 1100)
        self.assertEqual(ready.resources_at(ready.players[0].start).food, 1000)
        deployed = ready.next_turn().next_turn()
        self.assertEqual(len(deployed.units), 1)
        self.assertEqual(deployed.units[0].controller, world.players[1].player_id)
        expanded = deployed.next_turn().next_turn()
        self.assertGreater(len(expanded.controlled_tiles(expanded.players[1])), 1)

    def test_computer_attacks_only_when_odds_and_health_allow_it(self):
        human_home = Tile(-6, 0, "Land")
        computer_home = Tile(6, 0, "Land")
        source = Tile(0, 0, "Land")
        target = Tile(0, sqrt(3), "Land")
        players = (
            Player("Human", "human", "#d64545", human_home, "Home", "human"),
            Player(
                "Computer",
                "computer",
                "#348ce0",
                computer_home,
                "Enemy",
                "computer",
            ),
        )
        attacker = MapUnit("tank", 2, controller="computer")
        defender = MapUnit("infantry", 3, health=45, defence=0)
        world = WorldState(
            [human_home, computer_home, source, target],
            players,
            units=(attacker, defender),
        )
        for tile, player in ((target, players[0]), (source, players[1])):
            world = world.with_province(
                tile, replace(world.province_at(tile), owner_id=player.player_id)
            )
        shots = []
        fought = play_computer_turn(
            world,
            "computer",
            roll=lambda: 0.0,
            on_combat=lambda *shot: shots.append(shot),
        )
        self.assertIn("attack", fought.unit_at(source).used_actions)
        self.assertEqual(len(shots), 1)
        origin, impact, exchange = shots[0]
        self.assertEqual((origin, impact), (source, target))
        self.assertIn(exchange.defender_damage, range(30, 41))
        self.assertEqual(fought.unit_at(target).health, 45 - exchange.defender_damage)
        depleted = world.update_unit(replace(attacker, attack=0))
        supplied = play_computer_turn(depleted, "computer")
        self.assertEqual(supplied.unit_at(source).recovery, ("attack",))

        fragile = world.update_unit(replace(attacker, health=10))
        rested = play_computer_turn(
            fragile, "computer", roll=lambda: self.fail("Fragile unit attacked")
        )
        self.assertEqual(rested.unit_at(target).health, 45)
        self.assertIn("health", rested.unit_at(source).recovery)

    def test_healthy_infantry_can_break_a_deadlock_with_only_retreat_available(self):
        tiles = [Tile(0, i * sqrt(3), "Land") for i in range(4)]
        players = (
            Player("Human", "human", "#d64545", tiles[3], "Home", "human"),
            Player("Computer", "computer", "#348ce0", tiles[0], "Base", "computer"),
        )
        world = WorldState(
            tiles,
            players,
            units=(
                MapUnit("infantry", 1, controller="computer"),
                MapUnit("infantry", 2),
            ),
        )
        for i, owner in ((1, "computer"), (2, "human")):
            world = world.with_province(
                tiles[i], replace(world.provinces[i], owner_id=owner)
            )
        fought = play_computer_turn(world, "computer", roll=lambda: 0.99)
        self.assertIn(fought.unit_at(tiles[1]).health, range(60, 71))
        self.assertIn(fought.unit_at(tiles[2]).health, range(85, 96))

    def test_computer_moves_towards_and_conquers_enemy_capital(self):
        tiles = [Tile(0, i * sqrt(3), "Land") for i in range(4)]
        players = (
            Player("Human", "human", "#d64545", tiles[3], "Home", "human"),
            Player("Computer", "computer", "#348ce0", tiles[0], "Enemy", "computer"),
        )
        world = WorldState(
            tiles, players, units=(MapUnit("infantry", 1, controller="computer"),)
        )
        for tile in tiles[1:3]:
            world = world.with_province(
                tile, replace(world.province_at(tile), owner_id="computer")
            )
        world = world.next_turn()
        self.assertEqual(world.units[0].tile_index, 2)
        world = world.next_turn()
        self.assertEqual(world.units[0].tile_index, 3)
        self.assertEqual(world.owner(tiles[3]).player_id, "human")
        world = world.next_turn()
        self.assertEqual(world.result.winner_id, "computer")
