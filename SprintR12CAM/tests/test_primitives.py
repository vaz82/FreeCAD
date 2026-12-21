"""Tests for exact analytic 2D CAD profile primitives."""

import unittest
from sprint_r12_cam.operations import primitives


class ProfilePrimitiveTests(unittest.TestCase):
    def test_rectangle_uses_four_exact_lines(self):
        profile = primitives.rectangle(10, 20, 100, 50)
        self.assertTrue(profile.closed)
        self.assertEqual(profile.kind, "RECTANGLE")
        self.assertEqual(len(profile.entities), 4)
        self.assertTrue(all(item.kind == "LINE" for item in profile.entities))

    def test_circle_is_one_exact_circle_entity(self):
        profile = primitives.circle(20, 30, 10)
        self.assertTrue(profile.closed)
        self.assertEqual(len(profile.entities), 1)
        self.assertEqual(profile.entities[0].kind, "CIRCLE")
        self.assertEqual(profile.entities[0].data, (20.0, 30.0, 10.0))

    def test_arc_is_one_exact_arc_entity(self):
        profile = primitives.arc(0, 0, 10, 0, 90)
        self.assertFalse(profile.closed)
        self.assertEqual(len(profile.entities), 1)
        self.assertEqual(profile.entities[0].kind, "ARC")
        self.assertEqual(profile.entities[0].data, (0.0, 0.0, 10.0, 0.0, 90.0))

    def test_polyline_uses_exact_lines_and_can_close(self):
        profile = primitives.polyline([(0, 0), (10, 0), (10, 10)], closed=True)
        self.assertTrue(profile.closed)
        self.assertEqual(len(profile.entities), 3)
        self.assertTrue(all(item.kind == "LINE" for item in profile.entities))

    def test_regular_polygon_uses_requested_number_of_lines(self):
        profile = primitives.regular_polygon(0, 0, 10, 6)
        self.assertTrue(profile.closed)
        self.assertEqual(len(profile.entities), 6)

    def test_ellipse_is_one_exact_ellipse_entity(self):
        profile = primitives.ellipse(0, 0, 20, 10, rotation=30)
        self.assertTrue(profile.closed)
        self.assertEqual(len(profile.entities), 1)
        self.assertEqual(profile.entities[0].kind, "ELLIPSE")

    def test_invalid_dimensions_are_rejected(self):
        with self.assertRaises(ValueError):
            primitives.circle(0, 0, 0)
        with self.assertRaises(ValueError):
            primitives.rectangle(0, 0, -10, 20)
        with self.assertRaises(ValueError):
            primitives.regular_polygon(0, 0, 10, 2)


if __name__ == "__main__":
    unittest.main()
