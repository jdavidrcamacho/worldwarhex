"""Regression checks for reproducible headless games."""

import unittest

from world.simulate import simulate


class SimulationTests(unittest.TestCase):
    def test_seed_rotation_and_round_limit(self):
        first = simulate("Land", "small", 17, 0, 5)
        self.assertEqual(first, simulate("Land", "small", 17, 0, 5))
        self.assertEqual((first["rounds"], first["outcome"]), (5, "timeout"))
        rotated = simulate("Land", "small", 17, 1, 5)
        styles = [row["personality"] for row in first["players"].values()]
        self.assertEqual(
            [row["personality"] for row in rotated["players"].values()],
            styles[1:] + styles[:1],
        )
        for row in first["players"].values():
            self.assertEqual(sum(row["built"].values()), row["units_built"])
            self.assertGreater(row["upgrades"], 0)

    def test_custom_roster_and_territory_checkpoints_in_all_modes(self):
        from world.rules.game_mode import GameMode, VictorySettings

        for mode in GameMode:
            result = simulate(
                "Land",
                "small",
                4,
                1,
                10,
                personalities=("industrial", "defensive"),
                settings=VictorySettings(mode, 80),
            )
            self.assertEqual(result["mode"], mode.label)
            self.assertEqual(result["territory_percent"], 80)
            self.assertEqual(len(result["players"]), 2)
            for row in result["players"].values():
                self.assertEqual(row["first_built"]["infantry"], 1)
                self.assertEqual(row["territory_history"][10], row["territory"])
