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
