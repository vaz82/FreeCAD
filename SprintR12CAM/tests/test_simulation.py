"""Tests for the FreeCAD-independent orchestration of stock-removal simulation."""

import unittest

from sprint_r12_cam.setup import PanelSetup
from sprint_r12_cam.tools import ToolDefinition
from sprint_r12_cam.operations.line import Point2D
from sprint_r12_cam.operations.planar import RectangularContour
from sprint_r12_cam.simulation import simulate_planar_removal


class FakeShape:
    def __init__(self, cutters=()):
        self.cutters = tuple(cutters)

    def copy(self):
        return FakeShape(self.cutters)

    def fuse(self, other):
        return FakeShape(self.cutters + (other,))

    def cut(self, other):
        return FakeShape(self.cutters + (("cut", other),))

    def removeSplitter(self):
        return self


class FakePart:
    created = []

    @classmethod
    def makeCylinder(cls, radius, height, base, direction):
        item = ("cylinder", radius, height, base, direction)
        cls.created.append(item)
        return item


class RemovalSimulationTests(unittest.TestCase):
    def setUp(self):
        self.panel = PanelSetup(500, 1250, 54)
        self.tool = ToolDefinition(168, 10.0, 30.0)
        FakePart.created = []

    def test_simulation_builds_incremental_cutter_sweeps(self):
        path = RectangularContour(
            "BASE", 100, 100, 100, 80, 5, 168, "INSIDE", 2.5
        ).plan(self.panel, self.tool)
        result = simulate_planar_removal(
            FakeShape(), path, self.panel, self.tool, FakePart, lambda *xyz: xyz
        )

        self.assertEqual(len(result.passes), 2)
        self.assertEqual(
            [(item.depth_start, item.depth_end) for item in result.passes],
            [(0.0, 2.5), (2.5, 5.0)],
        )
        self.assertTrue(result.passes[0].removed_shape.cutters)
        first_cylinder = FakePart.created[0]
        self.assertEqual(first_cylinder[0], "cylinder")
        self.assertEqual(first_cylinder[1], 5.0)
        self.assertEqual(first_cylinder[2], 2.5)
        self.assertEqual(first_cylinder[3], (105.0, 105.0, 0.0))
        self.assertEqual(first_cylinder[4], (0.0, 0.0, 1.0))
        self.assertEqual(FakePart.created[-1][3][2], -2.5)

    def test_simulation_rejects_mismatched_tool(self):
        # Build a valid path, then verify the simulation's tool guard.
        from sprint_r12_cam.operations.planar import PlanarToolpath, PathSegment
        valid = PlanarToolpath(
            "TEST", "BASE", 99, 5,
            (PathSegment(Point2D(10, 10), Point2D(20, 10)),), (5,)
        )
        with self.assertRaises(ValueError):
            simulate_planar_removal(
                FakeShape(), valid, self.panel, self.tool, FakePart, lambda *xyz: xyz
            )


if __name__ == "__main__":
    unittest.main()
