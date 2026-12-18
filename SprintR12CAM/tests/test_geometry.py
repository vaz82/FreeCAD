"""Unit tests for machine-independent Sprint R12 geometry and operations."""

import unittest

from sprint_r12_cam.setup import PanelSetup
from sprint_r12_cam.geometry import face_frame
from sprint_r12_cam.operations.line import LineOperation, Point2D
from sprint_r12_cam.tools import ToolDefinition


class PanelGeometryTests(unittest.TestCase):
    def setUp(self):
        self.panel = PanelSetup(500, 1250, 54)

    def test_face_dimensions_and_depth(self):
        expected = {
            "BASE": (500, 1250, 54),
            "TOP": (500, 1250, 54),
            "FRONT": (500, 54, 1250),
            "BACK": (500, 54, 1250),
            "LEFT": (1250, 54, 500),
            "RIGHT": (1250, 54, 500),
        }
        for face, dims in expected.items():
            frame = face_frame(self.panel, face)
            self.assertEqual((frame.u_max, frame.v_max, frame.normal_depth_max), dims)

    def test_face_origins_and_normals(self):
        expected = {
            "BASE": ((0, 0, 0), (0, 0, -1)),
            "TOP": ((0, 0, 54), (0, 0, 1)),
            "FRONT": ((0, 0, 0), (0, -1, 0)),
            "BACK": ((0, 1250, 0), (0, 1, 0)),
            "LEFT": ((0, 0, 0), (-1, 0, 0)),
            "RIGHT": ((500, 0, 0), (1, 0, 0)),
        }
        for face, values in expected.items():
            frame = face_frame(self.panel, face)
            self.assertEqual((frame.origin, frame.normal), values)

    def test_line_validates_face_bounds_and_depth(self):
        op = LineOperation("BASE", Point2D(10, 20), Point2D(100, 20), 5, 168)
        self.assertEqual(
            op.global_points(self.panel, 0.5),
            ((10.0, 20.0, -0.5), (100.0, 20.0, -0.5)),
        )
        with self.assertRaises(ValueError):
            LineOperation("BASE", Point2D(10, 20), Point2D(600, 20), 5, 168).validate_for_panel(self.panel)
        with self.assertRaises(ValueError):
            LineOperation("BASE", Point2D(10, 20), Point2D(100, 20), 55, 168).validate_for_panel(self.panel)

    def test_tool_definition_requires_measured_positive_geometry(self):
        tool = ToolDefinition(168, 8.0, 25.0, "Fresa campione")
        self.assertEqual((tool.number, tool.diameter, tool.cutting_length), (168, 8.0, 25.0))
        for values in ((0, 8.0, 25.0), (168, 0, 25.0), (168, 8.0, 0)):
            with self.subTest(values=values):
                with self.assertRaises(ValueError):
                    ToolDefinition(*values)

    def test_panel_dimensions_must_be_finite_positive_numbers(self):
        for value in (0, -1, float("inf"), float("nan"), True):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    PanelSetup(value, 100, 10)


if __name__ == "__main__":
    unittest.main()
