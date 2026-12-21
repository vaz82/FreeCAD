"""Reusable 2D profile primitives for CAD drawing and CAM planning.

Coordinates are local to a selected panel face. The functions return ordered
2D points; they do not depend on FreeCAD or machine-specific coordinates.
"""

from dataclasses import dataclass
from math import cos, sin, radians, pi, isfinite


def _number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
        raise ValueError("{} must be a finite number".format(name))
    return float(value)


def _positive(value, name):
    value = _number(value, name)
    if value <= 0:
        raise ValueError("{} must be greater than zero".format(name))
    return value


@dataclass(frozen=True)
class Profile2D:
    kind: str
    points: tuple
    closed: bool

    def __post_init__(self):
        if len(self.points) < (3 if self.closed else 2):
            raise ValueError("Profile has too few points")
        if any(len(point) != 2 for point in self.points):
            raise ValueError("Profile points must be (X, Y) pairs")
        if any(self.points[index] == self.points[index + 1]
               for index in range(len(self.points) - 1)):
            raise ValueError("Profile cannot contain zero-length segments")
        distinct = self.points[:-1] if self.closed and self.points[0] == self.points[-1] else self.points
        if self.closed and len(set(distinct)) < 3:
            raise ValueError("A closed profile requires at least three distinct points")


def rectangle(x, y, width, height):
    x, y = _number(x, "X"), _number(y, "Y")
    width, height = _positive(width, "Width"), _positive(height, "Height")
    return Profile2D("RECTANGLE", (
        (x, y), (x + width, y), (x + width, y + height),
        (x, y + height), (x, y),
    ), True)


def circle(cx, cy, radius, segments=96):
    cx, cy = _number(cx, "Center X"), _number(cy, "Center Y")
    radius = _positive(radius, "Radius")
    if isinstance(segments, bool) or not isinstance(segments, int) or segments < 12:
        raise ValueError("Circle segments must be an integer >= 12")
    points = tuple(
        (cx + radius * cos(2 * pi * index / segments),
         cy + radius * sin(2 * pi * index / segments))
        for index in range(segments)
    )
    return Profile2D("CIRCLE", points + (points[0],), True)


def arc(cx, cy, radius, start_angle, end_angle, segments=48):
    cx, cy = _number(cx, "Center X"), _number(cy, "Center Y")
    radius = _positive(radius, "Radius")
    start_angle = _number(start_angle, "Start angle")
    end_angle = _number(end_angle, "End angle")
    if start_angle == end_angle:
        raise ValueError("Arc start and end angles must differ")
    if isinstance(segments, bool) or not isinstance(segments, int) or segments < 2:
        raise ValueError("Arc segments must be an integer >= 2")
    sweep = end_angle - start_angle
    points = tuple(
        (cx + radius * cos(radians(start_angle + sweep * index / segments)),
         cy + radius * sin(radians(start_angle + sweep * index / segments)))
        for index in range(segments + 1)
    )
    return Profile2D("ARC", points, False)


def polyline(points, closed=False):
    parsed = tuple((_number(point[0], "Point X"), _number(point[1], "Point Y"))
                   for point in points)
    if closed and parsed and parsed[0] != parsed[-1]:
        parsed += (parsed[0],)
    return Profile2D("POLYLINE", parsed, bool(closed))


def regular_polygon(cx, cy, radius, sides, rotation=0.0):
    cx, cy = _number(cx, "Center X"), _number(cy, "Center Y")
    radius = _positive(radius, "Circumradius")
    rotation = _number(rotation, "Rotation")
    if isinstance(sides, bool) or not isinstance(sides, int) or sides < 3:
        raise ValueError("A polygon requires at least 3 sides")
    points = tuple(
        (cx + radius * cos(radians(rotation) + 2 * pi * index / sides),
         cy + radius * sin(radians(rotation) + 2 * pi * index / sides))
        for index in range(sides)
    )
    return Profile2D("POLYGON", points + (points[0],), True)


def ellipse(cx, cy, radius_x, radius_y, rotation=0.0, segments=96):
    cx, cy = _number(cx, "Center X"), _number(cy, "Center Y")
    rx, ry = _positive(radius_x, "Radius X"), _positive(radius_y, "Radius Y")
    rotation = radians(_number(rotation, "Rotation"))
    if isinstance(segments, bool) or not isinstance(segments, int) or segments < 12:
        raise ValueError("Ellipse segments must be an integer >= 12")
    points = []
    for index in range(segments):
        angle = 2 * pi * index / segments
        x, y = rx * cos(angle), ry * sin(angle)
        points.append((cx + x * cos(rotation) - y * sin(rotation),
                       cy + x * sin(rotation) + y * cos(rotation)))
    return Profile2D("ELLIPSE", tuple(points) + (points[0],), True)
