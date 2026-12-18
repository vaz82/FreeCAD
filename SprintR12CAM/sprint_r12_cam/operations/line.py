"""Straight-line machining operation model."""

from dataclasses import dataclass
from math import isfinite

from sprint_r12_cam.geometry import face_frame


@dataclass(frozen=True)
class Point2D:
    x: float
    y: float

    def __post_init__(self):
        if not (isfinite(self.x) and isfinite(self.y)):
            raise ValueError("Point coordinates must be finite")


@dataclass(frozen=True)
class LineOperation:
    face: str
    start: Point2D
    end: Point2D
    depth: float
    tool_number: int

    def __post_init__(self):
        valid_faces = {"BASE", "TOP", "FRONT", "BACK", "LEFT", "RIGHT"}
        if self.face not in valid_faces:
            raise ValueError("Unsupported panel face: {}".format(self.face))
        if self.start == self.end:
            raise ValueError("A line operation must have non-zero length")
        if not isfinite(self.depth) or self.depth <= 0:
            raise ValueError("Depth must be a positive finite value in mm")
        if isinstance(self.tool_number, bool) or not isinstance(self.tool_number, int) or self.tool_number <= 0:
            raise ValueError("Tool number must be a positive integer")

    def validate_for_panel(self, panel):
        """Validate UV bounds and maximum material depth for the chosen face."""
        frame = face_frame(panel, self.face)
        for point in (self.start, self.end):
            if not (0 <= point.x <= frame.u_max and 0 <= point.y <= frame.v_max):
                raise ValueError(
                    "Point ({:.2f}, {:.2f}) is outside {} face bounds "
                    "(U 0–{:.2f}, V 0–{:.2f})".format(
                        point.x, point.y, self.face, frame.u_max, frame.v_max
                    )
                )
        if self.depth > frame.normal_depth_max:
            raise ValueError(
                "Depth {:.2f} mm exceeds panel dimension {:.2f} mm normal to {} face".format(
                    self.depth, frame.normal_depth_max, self.face
                )
            )
        return frame

    def global_points(self, panel, offset=0.0):
        frame = self.validate_for_panel(panel)
        return (
            frame.point(self.start.x, self.start.y, offset),
            frame.point(self.end.x, self.end.y, offset),
        )
