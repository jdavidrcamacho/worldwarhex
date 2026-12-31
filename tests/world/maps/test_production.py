import tkinter as tk
import unittest
from dataclasses import replace
from math import sqrt
from tkinter import ttk

from world.capitals.resources import CapitalResources
from world.maps.hexes import Tile
from world.maps.model import Player, WorldState
from world.maps.production import unit_capacity
from world.screens.unit_controls import build_unit_controls


class ProductionTests(unittest.TestCase):
    def setUp(self):
        self.home = Tile(0, 0, "Land")
        self.enemy = Tile(3, 0, "Land")
        self.sea = Tile(1.5, sqrt(3) / 2, "Sea")
        self.land = Tile(1.5, -sqrt(3) / 2, "Land")
        self.human = Player("Player", "human", "#d64545", self.home, "Home", "human")
        self.computer = Player(
            "Computer", "computer", "#348ce0", self.enemy, "Enemy", "computer"
        )
        self.world = WorldState(
            [self.home, self.enemy, self.sea, self.land], (self.human, self.computer)
        )

    def test_production_menu_keeps_tank_order_when_visiting_another_province(self):
        try:
            root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(f"Tk display unavailable: {error}")
        self.addCleanup(root.destroy)
        root.withdraw()
        panel = tk.Frame(root)
        orders, deployments = [], []
        refresh = build_unit_controls(panel, orders.append, deployments.append)

        def widgets(parent):
            for child in parent.winfo_children():
                yield child
                yield from widgets(child)

        selector = next(w for w in widgets(panel) if isinstance(w, ttk.Combobox))
        buttons = {w["text"]: w for w in widgets(panel) if isinstance(w, ttk.Button)}
        world = self.world
        for tile in (self.home, self.land):
            province = replace(
                world.province_at(tile),
                owner_id="human",
                resources=CapitalResources(2000, 2000, 4000, 40),
            )
            world = world.with_province(tile, province)
        world = world.produce(self.home, "infantry")
        refresh(world, self.home)
        selector.set("[land] Tank Division")
        selector.event_generate("<<ComboboxSelected>>")
        buttons["Produce"].invoke()
        self.assertEqual(orders, ["tank"])
        world = world.produce(self.home, orders[0])
        refresh(world, self.home)
        refresh(world, self.land)
        selector.set("[land] Infantry Division")
        selector.event_generate("<<ComboboxSelected>>")
        world = world.next_round()
        refresh(world, self.home)
        self.assertEqual(selector.get(), "[land] Tank Division")
        buttons["Deploy"].invoke()
        self.assertEqual(deployments, ["tank"])
        refresh(world, self.home, True)
        self.assertTrue(selector.instate(["disabled"]))
        world = world.deploy(self.home, deployments[0], 3)
        self.assertEqual(world.unit_at(self.land).kind, "tank")
        refresh(world, self.home)
        self.assertEqual(selector.get(), "[land] Infantry Division")
        self.assertTrue(selector.instate(["readonly"]))

    def test_orders_reserve_capacity_until_next_round_and_deploy_once(self):
        queued = self.world.produce(self.home, "infantry")
        self.assertEqual(queued.production_at(self.home).available(1000, 10), (0, 0))
        self.assertIs(queued.produce(self.home, "transport"), queued)
        self.assertIs(queued.deploy(self.home, "infantry", 3), queued)

        ready = queued.next_round()
        self.assertEqual(ready.production_at(self.home).available(1000, 10), (1000, 10))
        self.assertTrue(ready.can_deploy(self.home, "infantry"))
        deployed = ready.deploy(self.home, "infantry", 3)
        self.assertEqual(deployed.units[0].defence, 0)
        self.assertEqual(deployed.next_round().units[0].defence, 0)
        self.assertEqual(deployed.production_at(self.home).deployed, ("infantry",))
        self.assertIs(deployed.deploy(self.home, "infantry", 3), deployed)

    def test_deploy_requires_an_empty_adjacent_hex_of_the_right_terrain(self):
        ready = self.with_second_tile().produce(self.home, "infantry").next_round()
        self.assertEqual(ready.deployment_tiles(self.home, "infantry"), {3})
        self.assertIs(ready.deploy(self.home, "infantry", 2), ready)
        self.assertIs(ready.deploy(self.home, "infantry", 1), ready)
        deployed = ready.deploy(self.home, "infantry", 3)
        second = deployed.produce(self.home, "infantry").next_round()
        self.assertFalse(second.can_deploy(self.home, "infantry"))
        self.assertEqual(second.production_at(self.home).ready, ("infantry",))

    def test_fleet_requires_owned_coastal_land(self):
        self.assertFalse(self.world.can_produce(self.home, "transport"))
        upgrades = CapitalResources(1000, 1000, 2000, 20)
        world = self.world
        for tile in (self.home, self.enemy):
            world = world.with_province(
                tile, replace(world.province_at(tile), resources=upgrades)
            )
        ready = world.produce(self.home, "transport").next_round()
        self.assertEqual(ready.deployment_tiles(self.home, "transport"), {2})
        self.assertIs(ready.deploy(self.home, "transport", 3), ready)
        self.assertEqual(ready.deploy(self.home, "transport", 2).units[0].tile_index, 2)
        computer_order = world.produce(self.enemy, "transport")
        self.assertEqual(
            computer_order.production_at(self.enemy).pending, ("transport",)
        )
        self.assertEqual(computer_order.available_production(self.home), (1000, 20))
        self.assertEqual(computer_order.available_production(self.enemy), (200, 0))
        self.assertEqual(computer_order.unit_count(self.computer), 1)
        self.assertEqual(computer_order.player_unit_count, 0)
        self.assertIs(self.world.produce(self.sea, "transport"), self.world)
        inland = WorldState([self.home, self.enemy], (self.human, self.computer))
        self.assertFalse(inland.supports_unit(self.home, "transport"))
        self.assertTrue(inland.can_produce(self.home, "infantry"))

    def test_capacity_is_one_per_controlled_tile_up_to_thirty_five(self):
        self.assertEqual(self.world.unit_limit(self.human), 1)
        self.assertEqual(self.world.unit_limit(self.computer), 1)
        self.assertEqual(
            [unit_capacity(tiles) for tiles in (0, 3, 10, 30, 31, 35, 36)],
            [0, 3, 10, 30, 31, 35, 35],
        )

    def with_second_tile(self):
        return self.world.with_province(
            self.land, replace(self.world.province_at(self.land), owner_id="human")
        )

    def test_divisions_and_fleets_share_capacity_through_production_and_deployment(
        self,
    ):
        rich = CapitalResources(manpower=3000, food=3000, energy=3000, factories=30)
        world = self.with_second_tile().with_province(
            self.home, replace(self.world.province_at(self.home), resources=rich)
        )
        queued = (
            world.produce(self.home, "infantry")
            .next_round()
            .produce(self.home, "transport")
        )
        self.assertEqual(queued.player_unit_count, 2)
        for kind in ("infantry", "transport"):
            self.assertIs(queued.produce(self.home, kind), queued)

        ready = queued.next_round()
        deployed = ready.deploy(self.home, "infantry", 3)
        self.assertEqual(deployed.player_unit_count, 2)
        self.assertTrue(deployed.can_deploy(self.home, "transport"))
        self.assertIs(deployed.produce(self.home, "infantry"), deployed)

    def test_deleting_a_unit_frees_its_slot_without_removing_ready_orders(self):
        ready = self.with_second_tile().produce(self.home, "infantry").next_round()
        deployed = ready.deploy(self.home, "infantry", 3)
        self.assertIsNone(deployed.delete_unit(self.land).unit_at(self.land))

        full = deployed.next_round().produce(self.home, "infantry").next_round()
        self.assertEqual(full.player_unit_count, 2)
        self.assertFalse(full.can_produce(self.home, "infantry"))
        deleted = full.delete_unit(self.land)
        self.assertIsNone(deleted.unit_at(self.land))
        self.assertEqual(deleted.production_at(self.home).ready, ("infantry",))
        self.assertEqual(deleted.player_unit_count, 1)
        self.assertTrue(deleted.can_produce(self.home, "infantry"))

    def test_coastal_capital_development_matches_production_estimate(self):
        world = self.world
        for number in range(1, 16):
            resources = world.resources_at(self.home)
            self.assertEqual(resources.development_rounds(300, 35), max(0, 14 - number))
            for resource in ("food", "energy", "manpower", "factories"):
                world = world.increase_resource(resource, self.home)
            self.assertEqual(world.can_produce(self.home, "infantry"), number >= 3)
            for kind in ("artillery", "transport"):
                self.assertEqual(world.can_produce(self.home, kind), number >= 5)
            self.assertEqual(world.can_produce(self.home, "tank"), number >= 10)
            self.assertEqual(world.can_produce(self.home, "destroyer"), number >= 13)
            world = world.next_round()
