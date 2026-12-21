"""Analytic 2D profile primitives.

Curves are stored as exact geometric entities. No circle, arc or ellipse is
converted to a polygonal approximation.
"""
from dataclasses import dataclass
from math import isfinite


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
class Curve2D:
    kind: str
    data: tuple


@dataclass(frozen=True)
class Profile2D:
    kind: str
    entities: tuple
    closed: bool

    def __post_init__(self):
        if not self.entities:
            raise ValueError("Profile must contain at least one geometric entity")
        allowed = ("LINE", "CIRCLE", "ARC", "ELLIPSE")
        if any(not isinstance(item, Curve2D) or item.kind not in allowed
               for item in self.entities):
            raise ValueError("Profile contains an unsupported geometric entity")
        if self.closed and self.kind not in ("CIRCLE", "ELLIPSE") and not self.entities:
            raise ValueError("A closed profile requires geometry")


def _line_loop(points, kind):
    pts = tuple((_number(p[0], "X"), _number(p[1], "Y")) for p in points)
    if len(pts) < 2:
        raise ValueError("Profile has too few points")
    if pts[0] != pts[-1]:
        pts += (pts[0],)
    if len(set(pts[:-1])) < 3:
        raise ValueError("A closed profile requires at least three distinct points")
    entities = tuple(
        Curve2D("LINE", (pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1]))
        for i in range(len(pts) - 1)
    )
    return Profile2D(kind, entities, True)


def rectangle(x, y, width, height):
    x, y = _number(x, "X"), _number(y, "Y")
    width, height = _positive(width, "Width"), _positive(height, "Height")
    return _line_loop(((x, y), (x + width, y), (x + width, y + height),
                       (x, y + height)), "RECTANGLE")


def circle(cx, cy, radius):
    return Profile2D("CIRCLE", (Curve2D("CIRCLE", (
        _number(cx, "Center X"), _number(cy, "Center Y"),
        _positive(radius, "Radius"))),), True)


def arc(cx, cy, radius, start_angle, end_angle):
    start, end = _number(start_angle, "Start angle"), _number(end_angle, "End angle")
    if start == end:
        raise ValueError("Arc start and end angles must differ")
    return Profile2D("ARC", (Curve2D("ARC", (
        _number(cx, "Center X"), _number(cy, "Center Y"),
        _positive(radius, "Radius"), start, end)),), False)


def polyline(points, closed=False):
    pts = tuple((_number(p[0], "X"), _number(p[1], "Y")) for p in points)
    if len(pts) < (3 if closed else 2):
        raise ValueError("Profile has too few points")
    if any(pts[i] == pts[i + 1] for i in range(len(pts) - 1)):
        raise ValueError("Profile cannot contain zero-length segments")
    if closed:
        return _line_loop(pts, "POLYLINE")
    return Profile2D("POLYLINE", tuple(
        Curve2D("LINE", (pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1]))
        for i in range(len(pts) - 1)), False)


def regular_polygon(cx, cy, radius, sides, rotation=0.0):
    from math import cos, sin, radians, pi
    cx, cy = _number(cx, "Center X"), _number(cy, "Center Y")
    radius, rotation = _positive(radius, "Circumradius"), radians(_number(rotation, "Rotation"))
    if isinstance(sides, bool) or not isinstance(sides, int) or sides < 3:
        raise ValueError("A polygon requires at least 3 sides")
    pts = tuple((cx + radius * cos(rotation + 2*pi*i/sides),
                 cy + radius * sin(rotation + 2*pi*i/sides)) for i in range(sides))
    return _line_loop(pts, "POLYGON")


def ellipse(cx, cy, radius_x, radius_y, rotation=0.0):
    return Profile2D("ELLIPSE", (Curve2D("ELLIPSE", (
        _number(cx, "Center X"), _number(cy, "Center Y"),
        _positive(radius_x, "Radius X"), _positive(radius_y, "Radius Y"),
        _number(rotation, "Rotation"))),), True)
