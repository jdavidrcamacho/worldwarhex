import unittest

from world.capitals.resources import CapitalResources


class CapitalResourceTests(unittest.TestCase):
    def test_increases_stop_at_province_caps(self):
        resources = CapitalResources(
            manpower=4999, food=4999, energy=9999, factories=99
        )
        for resource in ("food", "manpower", "energy", "factories"):
            resources = resources.increase(resource)
            self.assertFalse(resources.can_increase(resource))
            self.assertIs(resources.increase(resource), resources)
        self.assertEqual(resources, CapitalResources(5000, 5000, 10000, 100))

    def test_manpower_requires_one_food_per_unit(self):
        resources = CapitalResources()
        self.assertEqual(resources.increase("manpower"), resources)

        updated = resources.increase("food").increase("manpower")
        self.assertEqual(updated, CapitalResources(manpower=1001, food=1001))
        self.assertFalse(updated.can_increase("manpower"))

    def test_next_factory_requires_another_hundred_energy(self):
        resources = CapitalResources(energy=1090)
        self.assertEqual(resources.increase("factories"), resources)

        updated = resources.increase("energy").increase("factories")
        self.assertEqual(updated, CapitalResources(energy=1100, factories=11))
        self.assertFalse(updated.can_increase("factories"))
