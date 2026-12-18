"""Machine-independent cutting tool definition."""

from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class ToolDefinition:
    number: int
    diameter: float
    cutting_length: float
    description: str = ""
    kind: str = "Fresa"

    def __post_init__(self):
        if isinstance(self.number, bool) or not isinstance(self.number, int) or not 1 <= self.number <= 9999:
            raise ValueError("Tool number must be an integer between 1 and 9999")
        for name in ("diameter", "cutting_length"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError("{} must be a finite positive value in mm".format(name))
            if not isfinite(value) or value <= 0:
                raise ValueError("{} must be a finite positive value in mm".format(name))
