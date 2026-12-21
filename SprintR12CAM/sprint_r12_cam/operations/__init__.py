"""Machine-independent CAM operation models."""

from .line import LineOperation, Point2D
from . import primitives
from .planar import (
    DrillPoint,
    DrillPointPath,
    PathSegment,
    PlanarToolpath,
    RectangularContour,
    RectangularPocket,
)

__all__ = [
    "LineOperation",
    "Point2D",
    "DrillPoint",
    "DrillPointPath",
    "PathSegment",
    "PlanarToolpath",
    "RectangularContour",
    "RectangularPocket",
]
