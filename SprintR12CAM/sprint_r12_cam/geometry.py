"""Panel-face coordinate frames shared by previews and CAM operations.

Local face coordinates are U/V in millimetres. They are deliberately
machine-independent; the TPA postprocessor must map them to verified machine
coordinates separately.
"""

from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class FaceFrame:
    face: str
    u_max: float
    v_max: float
    normal_depth_max: float
    origin: tuple
    u_axis: tuple
    v_axis: tuple
    normal: tuple

    def point(self, u, v, offset=0.0):
        """Return a global XYZ tuple for a local UV point and normal offset."""
        if not (isfinite(u) and isfinite(v) and isfinite(offset)):
            raise ValueError("Face coordinates and offset must be finite")
        if u < 0 or u > self.u_max or v < 0 or v > self.v_max:
            raise ValueError("Point lies outside the selected panel face")
        return tuple(
            self.origin[i] + u * self.u_axis[i] + v * self.v_axis[i]
            + offset * self.normal[i]
            for i in range(3)
        )


def face_frame(panel, face):
    """Build the documented UV frame for one of the six panel faces."""
    def dimension(property_name, field_name):
        value = getattr(panel, property_name, None)
        if value is None:
            value = getattr(panel, field_name)
        elif hasattr(value, "Value"):
            value = value.Value
        return float(value)

    length = dimension("PanelLength", "length")
    height = dimension("PanelHeight", "height")
    thickness = dimension("PanelThickness", "thickness")

    frames = {
        "BASE":  (length, height, thickness, (0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, -1)),
        "TOP":   (length, height, thickness, (0, 0, thickness), (1, 0, 0), (0, 1, 0), (0, 0, 1)),
        "FRONT": (length, thickness, height, (0, 0, 0), (1, 0, 0), (0, 0, 1), (0, -1, 0)),
        "BACK":  (length, thickness, height, (0, height, 0), (1, 0, 0), (0, 0, 1), (0, 1, 0)),
        "LEFT":  (height, thickness, length, (0, 0, 0), (0, 1, 0), (0, 0, 1), (-1, 0, 0)),
        "RIGHT": (height, thickness, length, (length, 0, 0), (0, 1, 0), (0, 0, 1), (1, 0, 0)),
    }
    if face not in frames:
        raise ValueError("Unsupported panel face: {}".format(face))
    u_max, v_max, depth_max, origin, u_axis, v_axis, normal = frames[face]
    return FaceFrame(face, u_max, v_max, depth_max, origin, u_axis, v_axis, normal)
