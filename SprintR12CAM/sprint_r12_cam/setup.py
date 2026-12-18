"""Machine-independent stock setup model."""

from dataclasses import dataclass


@dataclass(frozen=True)
class PanelSetup:
    """Rectangular panel dimensions in millimetres.

    The coordinate convention is X=length, Y=height, Z=thickness.
    The origin is the lower-left corner of the BASE face unless changed by
    a later, explicitly configured work coordinate system.
    """

    length: float
    height: float
    thickness: float
    material: str = ""

    def __post_init__(self):
        for name in ("length", "height", "thickness"):
            value = getattr(self, name)
            if not isinstance(value, (int, float)) or value <= 0:
                raise ValueError(f"{name} must be a positive number in mm")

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
