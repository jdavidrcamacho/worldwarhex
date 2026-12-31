import unittest

from world.capitals.resources import CapitalResources


class CapitalResourceTests(unittest.TestCase):
    def test_industry_requires_the_full_workforce(self):
        resources = CapitalResources(300, 300, 1200, 10)
        for resource, cost in (("energy", 100), ("factories", 200)):
            self.assertFalse(resources.can_increase(resource, cost - 1))
            self.assertTrue(resources.can_increase(resource, cost))
        self.assertEqual(CapitalResources(0, 0, 0, 0).development_rounds(500, 20), 11)

    def test_increases_stop_at_province_caps(self):
        resources = CapitalResources(
            manpower=4900, food=4900, energy=9800, factories=98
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
        self.assertEqual(updated, CapitalResources(manpower=1100, food=1100))
        self.assertFalse(updated.can_increase("manpower"))

    def test_next_factory_requires_another_hundred_energy(self):
        resources = CapitalResources(energy=1090)
        self.assertEqual(resources.increase("factories"), resources)

        updated = resources.increase("energy").increase("factories")
        self.assertEqual(updated, CapitalResources(energy=1290, factories=12))
        self.assertFalse(updated.can_increase("factories"))

    def test_partial_increases_are_blocked(self):
        resources = CapitalResources(900, 925, 1150, 10)
        self.assertEqual(resources.increase("manpower").manpower, 900)
        self.assertEqual(resources.increase("factories").factories, 10)
        self.assertEqual(resources.development_rounds(1000, 12), 1)
        self.assertEqual(
            CapitalResources(1500, 1500, 2400, 24).development_rounds(500, 40), 8
        )
