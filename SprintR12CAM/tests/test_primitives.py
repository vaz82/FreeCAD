"""Tests for reusable 2D CAD profile primitives."""

import unittest

from sprint_r12_cam.operations import primitives


class ProfilePrimitiveTests(unittest.TestCase):
    def test_rectangle_is_closed_and_has_four_sides(self):
        profile = primitives.rectangle(10, 20, 100, 50)
        self.assertTrue(profile.closed)
        self.assertEqual(profile.kind, "RECTANGLE")
        self.assertEqual(len(profile.points), 5)
        self.assertEqual(profile.points[0], profile.points[-1])

    def test_circle_is_closed(self):
        profile = primitives.circle(20, 30, 10)
        self.assertTrue(profile.closed)
        self.assertEqual(len(profile.points), 97)
        self.assertEqual(profile.points[0], profile.points[-1])

    def test_arc_is_open_and_respects_endpoints(self):
        profile = primitives.arc(0, 0, 10, 0, 90, 8)
        self.assertFalse(profile.closed)
        self.assertEqual(profile.points[0], (10.0, 0.0))
        self.assertAlmostEqual(profile.points[-1][0], 0.0)
        self.assertAlmostEqual(profile.points[-1][1], 10.0)

    def test_polyline_can_be_closed(self):
        profile = primitives.polyline([(0, 0), (10, 0), (10, 10)], closed=True)
        self.assertTrue(profile.closed)
        self.assertEqual(profile.points[0], profile.points[-1])

    def test_regular_polygon_has_requested_side_count(self):
        profile = primitives.regular_polygon(0, 0, 10, 6)
        self.assertTrue(profile.closed)
        self.assertEqual(len(profile.points) - 1, 6)

    def test_ellipse_is_closed(self):
        profile = primitives.ellipse(0, 0, 20, 10, rotation=30)
        self.assertTrue(profile.closed)
        self.assertEqual(profile.points[0], profile.points[-1])

    def test_invalid_dimensions_are_rejected(self):
        with self.assertRaises(ValueError):
            primitives.circle(0, 0, 0)
        with self.assertRaises(ValueError):
            primitives.rectangle(0, 0, -10, 20)
        with self.assertRaises(ValueError):
            primitives.regular_polygon(0, 0, 10, 2)


if __name__ == "__main__":
    unittest.main()
