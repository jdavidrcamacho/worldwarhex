"""Regression tests for turn navigation, pending orders and checkpoints."""

import unittest
from dataclasses import replace
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from world.maps.generation import generate_world
from world.maps.player_setup import PlayerSetup
from world.maps.terrain import LAND_ONLY
from world.maps.units import MapUnit
from world.save_file import autosave, load_world, save_world
from world.screens.round_summary import round_summary


class TurnControlTests(unittest.TestCase):
    def setUp(self):
        roster = (PlayerSetup("Ada", "Red"), PlayerSetup("Lin", "Blue"))
        world = generate_world(
            Random(42), roster=roster, size=(28, 18), map_type=LAND_ONLY
        )
        self.unit = MapUnit("infantry", 150, controller="player-1", defence=50)
        self.world = replace(world, units=(self.unit,))
        self.tile = world.tiles[150]

    def test_idle_only_includes_actionable_owned_units(self):
        enemy = replace(self.unit, tile_index=151, controller="player-2")
        deployed = replace(self.unit, tile_index=152, deployed_round=1)
        world = replace(self.world, units=(self.unit, enemy, deployed))
        self.assertEqual(world.idle_units(), (self.unit,))
        moved = world.move(self.tile, 149)
        self.assertFalse(moved.idle_units())
        self.assertIs(moved.cancel_order(moved.tiles[149]), moved)
        self.assertEqual(moved.next_turn().idle_units(), (enemy,))

    def test_cancel_keeps_rename_and_clears_only_pending_decision(self):
        renamed = self.unit.use_action("rename", 1)
        world = self.world.update_unit(renamed)
        for queued in (
            world.conquer(self.tile),
            world.update_unit(renamed.queue_recovery("defence", 1)),
        ):
            self.assertFalse(queued.idle_units())
            self.assertEqual(queued.cancel_order(self.tile), world)
            other = queued.next_turn()
            self.assertIs(other.cancel_order(self.tile), other)

    def test_recap_only_runs_when_round_wraps(self):
        recovering = replace(self.unit, tile_index=151).queue_recovery("defence", 1)
        world = replace(self.world, units=(self.unit, recovering))
        world = world.with_province(
            world.tiles[151], replace(world.provinces[151], owner_id="player-1")
        )
        world = world.with_province(
            world.tiles[152], replace(world.provinces[152], owner_id="player-1")
        )
        world = world.conquer(self.tile).produce(world.players[0].start, "infantry")
        reports = []

        def report(before, after):
            reports.append(round_summary(before, after, self.world.statistics))

        second = world.next_turn(on_round=report)
        self.assertFalse(reports)
        second.next_turn(on_round=report)
        self.assertEqual(len(reports), 1)
        self.assertIn("Captured 1  ·  Built 1  ·  Recovered 1  ·  Lost 0", reports[0])

    def test_checkpoint_round_trip_and_manual_save_isolation(self):
        with TemporaryDirectory() as directory:
            manual = Path(directory) / "match.json"
            save_world(manual, self.world)
            original = manual.read_bytes()
            updated = self.world.conquer(self.tile).next_turn()
            checkpoint = autosave(manual, updated)
            self.assertEqual(load_world(checkpoint), updated)
            self.assertEqual(autosave(checkpoint, updated.next_turn()), checkpoint)
            self.assertEqual(load_world(checkpoint).round_number, 2)
            self.assertEqual(manual.read_bytes(), original)
            nested = checkpoint.parent / "manual.json"
            save_world(nested, self.world)
            self.assertNotEqual(autosave(nested, updated), nested)
            self.assertEqual(load_world(nested), self.world)
