"""Straight-line machining operation model."""

from dataclasses import dataclass
from math import isfinite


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
            raise ValueError(f"Unsupported panel face: {self.face}")
        if self.start == self.end:
            raise ValueError("A line operation must have non-zero length")
        if not isfinite(self.depth) or self.depth <= 0:
            raise ValueError("Depth must be a positive finite value in mm")
        if not isinstance(self.tool_number, int) or self.tool_number <= 0:
            raise ValueError("Tool number must be a positive integer")
