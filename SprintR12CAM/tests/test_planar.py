"""Tests for machine-independent planar CAM path planning."""

import unittest

from sprint_r12_cam.setup import PanelSetup
from sprint_r12_cam.tools import ToolDefinition
from sprint_r12_cam.operations.line import Point2D
from sprint_r12_cam.operations.planar import (
    DrillPoint,
    ProfileContour,
    RectangularContour,
    RectangularPocket,
)


class PlanarPathTests(unittest.TestCase):
    def setUp(self):
        self.panel = PanelSetup(500, 1250, 54)
        self.tool = ToolDefinition(168, 10.0, 30.0)

    def test_inside_contour_compensates_by_tool_radius(self):
        op = RectangularContour("BASE", 100, 100, 100, 80, 5, 168, "INSIDE", 2.5)
        path = op.plan(self.panel, self.tool)
        self.assertEqual(len(path.segments), 4)
        self.assertEqual(path.segments[0].start, Point2D(105, 105))
        self.assertEqual(path.segments[0].end, Point2D(195, 105))
        self.assertEqual(path.segments[-1].end, Point2D(105, 105))
        self.assertEqual(path.depth_passes, (2.5, 5.0))
        self.assertEqual(path.global_passes(self.panel)[0][0][0][2], 2.5)
        self.assertEqual(path.global_passes(self.panel)[1][0][0][2], 5.0)

    def test_outside_contour_offsets_centreline_outside_nominal_rectangle(self):
        op = RectangularContour("BASE", 100, 100, 100, 80, 5, 168, "OUTSIDE", 2.5)
        path = op.plan(self.panel, self.tool)
        self.assertEqual(path.segments[0].start, Point2D(100, 95))
        self.assertEqual(path.segments[0].end, Point2D(200, 95))
        self.assertEqual(len(path.segments), 36)  # 4 straight sides + 4 x 8 arc chords
        # The external offset extends beyond the stock and must not be clipped.
        mapped = path.global_segments(self.panel)
        self.assertEqual(mapped[0][0], (100.0, 95.0, 5.0))
        self.assertEqual(mapped[-1][1], (100.0, 95.0, 5.0))

    def test_contour_rejects_too_small_rectangle_and_excess_depth(self):
        with self.assertRaises(ValueError):
            RectangularContour("BASE", 10, 10, 8, 8, 5, 168, "INSIDE", 2.5).plan(self.panel, self.tool)
        with self.assertRaises(ValueError):
            RectangularContour("BASE", 10, 10, 100, 80, 55, 168, "INSIDE", 2.5).plan(self.panel, self.tool)

    def test_pocket_generates_raster_segments_with_bounded_stepover(self):
        op = RectangularPocket("BASE", 100, 100, 100, 80, 5, 168, 5, 2.5)
        path = op.plan(self.panel, self.tool)
        self.assertGreater(len(path.segments), 1)
        self.assertEqual(path.depth_passes, (2.5, 5.0))
        self.assertEqual(path.segments[0].start.x, 105)
        self.assertEqual(path.segments[0].end.x, 195)
        rows = [segment.start.y for segment in path.segments]
        self.assertLessEqual(max(b - a for a, b in zip(rows, rows[1:])), 5.0)

    def test_pocket_rejects_oversized_stepover_and_out_of_face(self):
        with self.assertRaises(ValueError):
            RectangularPocket("BASE", 10, 10, 100, 80, 5, 168, 11, 2.5).plan(self.panel, self.tool)
        with self.assertRaises(ValueError):
            RectangularPocket("BASE", 450, 10, 100, 80, 5, 168, 0, 2.5).plan(self.panel, self.tool)

    def test_drill_point_requires_edge_clearance_and_tool_reach(self):
        result = DrillPoint("BASE", Point2D(50, 50), 10, 168).plan(self.panel, self.tool)
        self.assertEqual(result.tool_number, 168)
        self.assertEqual(result.center, Point2D(50, 50))
        self.assertEqual(result.global_center(self.panel), (50.0, 50.0, 10.0))
        top_result = DrillPoint("TOP", Point2D(50, 50), 10, 168).plan(self.panel, self.tool)
        self.assertEqual(top_result.global_center(self.panel), (50.0, 50.0, 44.0))
        with self.assertRaises(ValueError):
            DrillPoint("BASE", Point2D(2, 50), 10, 168).plan(self.panel, self.tool)
        with self.assertRaises(ValueError):
            DrillPoint("BASE", Point2D(50, 50), 31, 168).plan(self.panel, self.tool)


    def test_closed_cad_profile_converts_to_center_contour(self):
        points = ((100, 100), (200, 100), (200, 180), (100, 180), (100, 100))
        op = ProfileContour("BASE", points, 5, 168, "CENTER", 2.5)
        path = op.plan(self.panel, self.tool)
        self.assertEqual(path.operation, "PROFILE_CONTOUR_CENTER")
        self.assertEqual(path.depth_passes, (2.5, 5.0))
        self.assertEqual(path.segments[0].start, Point2D(100, 100))
        self.assertEqual(path.segments[-1].end, Point2D(100, 100))

    def test_closed_cad_profile_applies_inside_and_outside_compensation(self):
        points = ((100, 100), (200, 100), (200, 180), (100, 180), (100, 100))
        inside = ProfileContour("BASE", points, 5, 168, "INSIDE", 2.5).plan(
            self.panel, self.tool
        )
        outside = ProfileContour("BASE", points, 5, 168, "OUTSIDE", 2.5).plan(
            self.panel, self.tool
        )
        self.assertEqual(inside.segments[0].start, Point2D(105, 105))
        self.assertEqual(outside.segments[0].start, Point2D(95, 95))

    def test_profile_contour_rejects_open_or_out_of_face_profiles(self):
        with self.assertRaises(ValueError):
            ProfileContour("BASE", ((10, 10), (100, 10), (100, 100)),
                           5, 168, "CENTER", 2.5).plan(self.panel, self.tool)
        with self.assertRaises(ValueError):
            ProfileContour("BASE", ((450, 10), (490, 10), (490, 100),
                                    (450, 100), (450, 10)),
                           5, 168, "CENTER", 2.5).plan(self.panel, self.tool)

    def test_tool_number_must_match_operation(self):
        with self.assertRaises(ValueError):
            RectangularContour("BASE", 100, 100, 100, 80, 5, 99, "INSIDE", 2.5).plan(self.panel, self.tool)


if __name__ == "__main__":
    unittest.main()
