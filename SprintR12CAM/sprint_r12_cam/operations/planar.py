"""Machine-independent 2D CAM path planning.

This module produces planar cutter-centre paths only. It deliberately does
not invent feed rates, spindle speeds, depth-per-pass, safe heights, machine
kinematics, clamping clearances or TPA fields.
"""

from dataclasses import dataclass
from math import ceil, isfinite

from sprint_r12_cam.geometry import face_frame
from sprint_r12_cam.operations.line import Point2D


def _finite(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("{} must be a finite number".format(label))
    if not isfinite(value):
        raise ValueError("{} must be a finite number".format(label))
    return float(value)


def _positive(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("{} must be a positive finite number".format(label))
    if not isfinite(value) or value <= 0:
        raise ValueError("{} must be a positive finite number".format(label))
    return float(value)


def _tool_values(tool):
    number = getattr(tool, "number", getattr(tool, "ToolNumber", None))
    diameter = getattr(tool, "diameter", getattr(tool, "Diameter", None))
    length = getattr(tool, "cutting_length", getattr(tool, "CuttingLength", None))
    diameter = getattr(diameter, "Value", diameter)
    length = getattr(length, "Value", length)
    if isinstance(number, bool) or not isinstance(number, int) or number <= 0:
        raise ValueError("A valid tool number is required")
    return number, _positive(diameter, "Tool diameter"), _positive(length, "Tool cutting length")


def _depth_levels(final_depth, stepdown):
    final_depth = _positive(final_depth, "Final depth")
    stepdown = _positive(stepdown, "Stepdown")
    count = int(ceil(final_depth / stepdown))
    return tuple(min(final_depth, index * stepdown) for index in range(1, count + 1))


@dataclass(frozen=True)
class PathSegment:
    start: Point2D
    end: Point2D
    kind: str = "CUT"

    def __post_init__(self):
        if self.kind != "CUT":
            raise ValueError("Only explicit CUT segments are supported")
        if self.start == self.end:
            raise ValueError("Path segment cannot have zero length")


@dataclass(frozen=True)
class PlanarToolpath:
    operation: str
    face: str
    tool_number: int
    depth: float
    segments: tuple
    depth_passes: tuple = ()

    def __post_init__(self):
        if not self.segments:
            raise ValueError("Toolpath must contain at least one segment")
        if any(not isinstance(segment, PathSegment) for segment in self.segments):
            raise ValueError("Toolpath segments must be PathSegment instances")
        if not self.depth_passes:
            object.__setattr__(self, "depth_passes", (self.depth,))
        if any(
            isinstance(value, bool) or not isinstance(value, (int, float))
            or not isfinite(value) or value <= 0 or value > self.depth
            for value in self.depth_passes
        ):
            raise ValueError("Depth passes must be positive and no deeper than final depth")
        if tuple(sorted(set(self.depth_passes))) != self.depth_passes:
            raise ValueError("Depth passes must be unique and strictly increasing")

    def global_segments(self, panel, normal_offset=None):
        """Map cutter-centre segments to XYZ at final depth by default.

        Pass normal_offset=0.0 to inspect the path on the face surface.
        """
        frame = face_frame(panel, self.face)
        offset = -self.depth if normal_offset is None else _finite(
            normal_offset, "Normal offset"
        )

        def map_point(point):
            u = _finite(point.x, "U coordinate")
            v = _finite(point.y, "V coordinate")
            return tuple(
                frame.origin[i] + u * frame.u_axis[i] + v * frame.v_axis[i]
                + offset * frame.normal[i]
                for i in range(3)
            )

        return tuple(
            (map_point(segment.start), map_point(segment.end))
            for segment in self.segments
        )

    def global_passes(self, panel):
        """Map the planar path to XYZ at each explicit depth pass."""
        frame = face_frame(panel, self.face)
        result = []
        for depth in self.depth_passes:
            mapped_segments = []
            for segment in self.segments:
                endpoints = []
                for point in (segment.start, segment.end):
                    endpoints.append(tuple(
                        frame.origin[i] + point.x * frame.u_axis[i]
                        + point.y * frame.v_axis[i] - depth * frame.normal[i]
                        for i in range(3)
                    ))
                mapped_segments.append(tuple(endpoints))
            result.append(tuple(mapped_segments))
        return tuple(result)


@dataclass(frozen=True)
class RectangularContour:
    face: str
    x: float
    y: float
    width: float
    height: float
    depth: float
    tool_number: int
    side: str = "INSIDE"
    stepdown: float = 0.0

    def plan(self, panel, tool):
        """Create a closed rectangular contour with cutter-radius compensation.

        INSIDE keeps the cutter centre inside the nominal rectangle.
        OUTSIDE offsets the cutter centre outside it; this can extend beyond
        the stock boundary and is therefore not a machine/clamp safety check.
        """
        frame = face_frame(panel, self.face)
        x, y = _finite(self.x, "Contour X"), _finite(self.y, "Contour Y")
        width = _positive(self.width, "Contour width")
        height = _positive(self.height, "Contour height")
        depth = _positive(self.depth, "Contour depth")
        stepdown = _positive(self.stepdown, "Contour stepdown")
        if self.side not in ("INSIDE", "OUTSIDE"):
            raise ValueError("Contour side must be INSIDE or OUTSIDE")
        number, diameter, cutting_length = _tool_values(tool)
        if number != self.tool_number:
            raise ValueError("Selected tool number does not match the operation")
        if depth > frame.normal_depth_max or depth > cutting_length:
            raise ValueError("Contour depth exceeds panel or tool cutting limit")
        radius = diameter / 2.0
        if self.side == "INSIDE":
            left, bottom = x + radius, y + radius
            right, top = x + width - radius, y + height - radius
        else:
            left, bottom = x - radius, y - radius
            right, top = x + width + radius, y + height + radius
        if right <= left or top <= bottom:
            raise ValueError("Contour is too small for the selected tool diameter")
        if self.side == "INSIDE":
            if x < 0 or y < 0 or x + width > frame.u_max or y + height > frame.v_max:
                raise ValueError("Nominal contour lies outside the selected panel face")
        else:
            # External compensation is permitted geometrically, but require
            # the nominal rectangle itself to be on the selected face.
            if x < 0 or y < 0 or x + width > frame.u_max or y + height > frame.v_max:
                raise ValueError("Nominal contour lies outside the selected panel face")
        if self.side == "INSIDE":
            points = (
                Point2D(left, bottom),
                Point2D(right, bottom),
                Point2D(right, top),
                Point2D(left, top),
                Point2D(left, bottom),
            )
        else:
            # Rounded external offset: quarter-circle joins are sampled into
            # short linear chords so the path remains serializable as lines.
            points = [Point2D(x, y - radius), Point2D(x + width, y - radius)]

            def append_arc(cx, cy, start_degrees, end_degrees, steps=8):
                from math import cos, radians, sin
                for index in range(1, steps + 1):
                    angle = radians(
                        start_degrees + (end_degrees - start_degrees) * index / steps
                    )
                    points.append(
                        Point2D(cx + radius * cos(angle), cy + radius * sin(angle))
                    )

            append_arc(x + width, y, -90, 0)
            points.append(Point2D(x + width + radius, y + height))
            append_arc(x + width, y + height, 0, 90)
            points.append(Point2D(x, y + height + radius))
            append_arc(x, y + height, 90, 180)
            points.append(Point2D(x - radius, y))
            append_arc(x, y, 180, 270)

        segments = tuple(
            PathSegment(points[index], points[index + 1])
            for index in range(len(points) - 1)
        )
        return PlanarToolpath(
            "RECTANGULAR_CONTOUR_" + self.side, self.face, number,
            depth, segments, _depth_levels(depth, stepdown)
        )


@dataclass(frozen=True)
class RectangularPocket:
    face: str
    x: float
    y: float
    width: float
    height: float
    depth: float
    tool_number: int
    stepover: float = 0.0
    stepdown: float = 0.0

    def plan(self, panel, tool):
        """Generate parallel raster clearing passes at one specified depth.

        A zero stepover selects 70% of tool diameter. This is a geometric
        planning default, not a feed/speed or machine technology parameter.
        """
        frame = face_frame(panel, self.face)
        x, y = _finite(self.x, "Pocket X"), _finite(self.y, "Pocket Y")
        width = _positive(self.width, "Pocket width")
        height = _positive(self.height, "Pocket height")
        depth = _positive(self.depth, "Pocket depth")
        stepdown = _positive(self.stepdown, "Pocket stepdown")
        number, diameter, cutting_length = _tool_values(tool)
        if number != self.tool_number:
            raise ValueError("Selected tool number does not match the operation")
        if depth > frame.normal_depth_max or depth > cutting_length:
            raise ValueError("Pocket depth exceeds panel or tool cutting limit")
        if x < 0 or y < 0 or x + width > frame.u_max or y + height > frame.v_max:
            raise ValueError("Pocket lies outside the selected panel face")
        radius = diameter / 2.0
        inner_width, inner_height = width - diameter, height - diameter
        if inner_width <= 0 or inner_height <= 0:
            raise ValueError("Pocket is too small for the selected tool diameter")
        step = diameter * 0.7 if self.stepover == 0 else _positive(self.stepover, "Pocket stepover")
        if step > diameter:
            raise ValueError("Pocket stepover cannot exceed tool diameter")
        intervals = int(ceil(inner_height / step))
        if intervals <= 1:
            rows = [y + radius + inner_height / 2.0]
        else:
            rows = [
                y + radius + i * inner_height / intervals
                for i in range(intervals + 1)
            ]
        segments = []
        for index, row in enumerate(rows):
            start_x, end_x = (
                (x + radius, x + width - radius)
                if index % 2 == 0
                else (x + width - radius, x + radius)
            )
            segments.append(PathSegment(Point2D(start_x, row), Point2D(end_x, row)))
        return PlanarToolpath(
            "RECTANGULAR_POCKET_RASTER", self.face, number,
            depth, tuple(segments), _depth_levels(depth, stepdown)
        )


@dataclass(frozen=True)
class DrillPoint:
    face: str
    center: Point2D
    depth: float
    tool_number: int

    def plan(self, panel, tool):
        """Validate a drill centre and return a point operation descriptor."""
        frame = face_frame(panel, self.face)
        depth = _positive(self.depth, "Drilling depth")
        number, diameter, cutting_length = _tool_values(tool)
        if number != self.tool_number:
            raise ValueError("Selected tool number does not match the operation")
        if depth > frame.normal_depth_max or depth > cutting_length:
            raise ValueError("Drilling depth exceeds panel or tool cutting limit")
        radius = diameter / 2.0
        if not (radius <= self.center.x <= frame.u_max - radius
                and radius <= self.center.y <= frame.v_max - radius):
            raise ValueError("Drill centre does not provide full tool clearance on the face")
        return DrillPointPath(self.face, number, self.center, depth)


@dataclass(frozen=True)
class DrillPointPath:
    face: str
    tool_number: int
    center: Point2D
    depth: float

    def global_center(self, panel, normal_offset=None):
        """Return the drill target XYZ at final depth by default."""
        frame = face_frame(panel, self.face)
        offset = -self.depth if normal_offset is None else _finite(
            normal_offset, "Normal offset"
        )
        return frame.point(self.center.x, self.center.y, offset)


@dataclass(frozen=True)
class ProfileContour:
    """Closed CAD profile converted to a cutter-centre contour.

    The input is a closed polygonal approximation in local face coordinates.
    Offset joins use line intersections (miter joins); this is suitable for
    initial profile CAM planning, not a guarantee of valid offsets for every
    concave/self-intersecting polygon.
    """

    face: str
    points: tuple
    depth: float
    tool_number: int
    compensation: str = "CENTER"
    stepdown: float = 0.0

    @staticmethod
    def _cross(a, b):
        return a[0] * b[1] - a[1] * b[0]

    @classmethod
    def _offset_polygon(cls, points, distance):
        from math import hypot

        vertices = list(points[:-1])
        area = sum(
            vertices[index][0] * vertices[(index + 1) % len(vertices)][1]
            - vertices[(index + 1) % len(vertices)][0] * vertices[index][1]
            for index in range(len(vertices))
        ) / 2.0
        if abs(area) < 1e-8:
            raise ValueError("Closed profile has zero area")
        orientation = 1.0 if area > 0 else -1.0
        lines = []
        for index, point in enumerate(vertices):
            nxt = vertices[(index + 1) % len(vertices)]
            dx, dy = nxt[0] - point[0], nxt[1] - point[1]
            length = hypot(dx, dy)
            if length < 1e-8:
                raise ValueError("Profile contains a zero-length edge")
            # Right-hand normal is outward for counter-clockwise input.
            nx, ny = orientation * dy / length, -orientation * dx / length
            lines.append(((point[0] + nx * distance, point[1] + ny * distance),
                          (dx, dy)))
        result = []
        for index in range(len(vertices)):
            p1, d1 = lines[index - 1]
            p2, d2 = lines[index]
            denominator = cls._cross(d1, d2)
            if abs(denominator) < 1e-10:
                result.append(((p1[0] + p2[0]) / 2.0, (p1[1] + p2[1]) / 2.0))
                continue
            delta = (p2[0] - p1[0], p2[1] - p1[1])
            t = cls._cross(delta, d2) / denominator
            result.append((p1[0] + t * d1[0], p1[1] + t * d1[1]))
        return tuple(result + [result[0]])

    def plan(self, panel, tool):
        frame = face_frame(panel, self.face)
        depth = _positive(self.depth, "Profile contour depth")
        stepdown = _positive(self.stepdown, "Profile contour stepdown")
        number, diameter, cutting_length = _tool_values(tool)
        if number != self.tool_number:
            raise ValueError("Selected tool number does not match the operation")
        if depth > frame.normal_depth_max or depth > cutting_length:
            raise ValueError("Profile contour depth exceeds panel or tool cutting limit")
        if self.compensation not in ("CENTER", "INSIDE", "OUTSIDE"):
            raise ValueError("Compensation must be CENTER, INSIDE or OUTSIDE")
        points = tuple(
            (_finite(point[0], "Profile U"), _finite(point[1], "Profile V"))
            for point in self.points
        )
        if len(points) < 4 or points[0] != points[-1]:
            raise ValueError("CAM profile must be closed and contain at least three vertices")
        if len(set(points[:-1])) < 3:
            raise ValueError("CAM profile requires at least three distinct vertices")
        for u, v in points:
            if not (0 <= u <= frame.u_max and 0 <= v <= frame.v_max):
                raise ValueError("Nominal profile lies outside the selected panel face")
        radius = diameter / 2.0
        if self.compensation == "CENTER":
            path_points = points
        else:
            # Positive distance is outward; negative distance is inward.
            distance = radius if self.compensation == "OUTSIDE" else -radius
            path_points = self._offset_polygon(points, distance)
        if self.compensation == "INSIDE":
            if any(not (0 <= u <= frame.u_max and 0 <= v <= frame.v_max)
                   for u, v in path_points):
                raise ValueError("Inside compensation collapses or exits the panel face")
        segments = tuple(
            PathSegment(Point2D(*path_points[index]), Point2D(*path_points[index + 1]))
            for index in range(len(path_points) - 1)
        )
        return PlanarToolpath(
            "PROFILE_CONTOUR_" + self.compensation, self.face, number,
            depth, segments, _depth_levels(depth, stepdown)
        )
