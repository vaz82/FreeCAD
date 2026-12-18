"""Machine-independent stock setup model."""

from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class PanelSetup:
    """Rectangular panel dimensions in millimetres.

    Global axes: X=length, Y=height, Z=thickness. Origin: lower-left
    corner of BASE. Face-local U/V frames are defined in geometry.py.
    """

    length: float
    height: float
    thickness: float
    material: str = ""

    def __post_init__(self):
        for name in ("length", "height", "thickness"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError("{} must be a finite positive number in mm".format(name))
            if not isfinite(value) or value <= 0:
                raise ValueError("{} must be a finite positive number in mm".format(name))

    @property
    def faces(self):
        return ("BASE", "TOP", "FRONT", "BACK", "LEFT", "RIGHT")

    @property
    def dimensions(self):
        return {
            "length": float(self.length),
            "height": float(self.height),
            "thickness": float(self.thickness),
        }
