import unittest
from random import Random

from world.maps.generation import generate_world
from world.maps.viewport import MAX_ZOOM, MapViewport


class MapViewportTests(unittest.TestCase):
    def setUp(self):
        self.view = MapViewport(generate_world(Random(42)).tiles)

    def test_zoom_keeps_the_map_point_under_the_pointer(self):
        width, height = 800, 600
        x, y = 460, 270
        self.view.zoom_at(width / 2, height / 2, width, height, 2)
        radius, left, top = self.view.layout(width, height)
        expected = ((x - left) / radius, (y - top) / radius)

        self.view.zoom_at(x, y, width, height, 1.2)
        radius, left, top = self.view.layout(width, height)

        self.assertAlmostEqual((x - left) / radius, expected[0])
        self.assertAlmostEqual((y - top) / radius, expected[1])

    def test_pan_moves_view_and_reset_restores_fit_after_resize(self):
        width, height = 800, 600
        self.view.zoom_at(400, 300, width, height, 100)
        self.assertEqual(self.view.zoom, MAX_ZOOM)
        radius, left, top = self.view.layout(width, height)

        self.view.pan(35, -20, width, height)

        self.assertEqual(self.view.layout(width, height), (radius, left + 35, top - 20))
        narrower = self.view.layout(500, height)
        self.assertLess(narrower[0], radius)
        self.view.zoom_at(250, 300, 500, height, 0.001)
        self.assertEqual(self.view.zoom, 1)
        self.assertEqual((self.view.offset_x, self.view.offset_y), (0, 0))
