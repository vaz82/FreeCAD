"""Simplified 2.5D stock-removal simulation for planar toolpaths.

The cutter is represented as a cylindrical end mill. The module deliberately
makes no claim about flute geometry, holder clearance, machine kinematics,
feeds, spindle data or collision safety.
"""

from dataclasses import dataclass
from math import ceil, hypot

from sprint_r12_cam.geometry import face_frame


@dataclass(frozen=True)
class RemovalPass:
    depth_start: float
    depth_end: float
    removed_shape: object
    remaining_stock: object


@dataclass(frozen=True)
class RemovalSimulation:
    passes: tuple
    final_stock: object
    cutter_model: str = "Cylindrical end mill; simplified swept-volume approximation"


def _value(obj, *names):
    for name in names:
        value = getattr(obj, name, None)
        if value is not None:
            return float(getattr(value, "Value", value))
    raise ValueError("Missing tool dimension: {}".format("/".join(names)))


def _tool_dimensions(tool):
    diameter = _value(tool, "diameter", "Diameter")
    if diameter <= 0:
        raise ValueError("Tool diameter must be positive")
    number = getattr(tool, "number", getattr(tool, "ToolNumber", None))
    if number is None:
        raise ValueError("Tool number is required")
    return int(number), diameter / 2.0


def _segment_points(start, end, spacing):
    dx, dy = end.x - start.x, end.y - start.y
    length = hypot(dx, dy)
    count = max(1, int(ceil(length / spacing)))
    return tuple(
        (start.x + dx * index / count, start.y + dy * index / count)
        for index in range(count + 1)
    )


def simulate_planar_removal(stock, toolpath, panel, tool, part_module, vector_factory):
    """Return sequential remaining-stock shapes for every Z pass.

    Each CUT segment is approximated by overlapping vertical cylinders whose
    axes follow the selected face normal. Cylinders span only the incremental
    depth between consecutive passes. The approximation is suitable for
    visual material-removal feedback, not machine-safety validation.
    """
    number, radius = _tool_dimensions(tool)
    if number != toolpath.tool_number:
        raise ValueError("Selected tool number does not match the toolpath")
    if not toolpath.segments:
        raise ValueError("Toolpath contains no cutting segments")

    frame = face_frame(panel, toolpath.face)
    if not toolpath.depth_passes:
        raise ValueError("Toolpath has no depth passes")

    current_stock = stock.copy()
    previous_depth = 0.0
    results = []

    for depth in toolpath.depth_passes:
        increment = float(depth) - previous_depth
        if increment <= 0:
            raise ValueError("Depth passes must be strictly increasing")
        cutters = []
        for segment in toolpath.segments:
            for u, v in _segment_points(segment.start, segment.end, radius / 2.0):
                base = tuple(
                    frame.origin[i] + u * frame.u_axis[i] + v * frame.v_axis[i]
                    - previous_depth * frame.normal[i]
                    for i in range(3)
                )
                inward = tuple(-component for component in frame.normal)
                cutters.append(part_module.makeCylinder(
                    radius, increment,
                    vector_factory(*base), vector_factory(*inward)
                ))

        if not cutters:
            raise ValueError("No cutter geometry could be generated")
        swept_volume = cutters[0]
        for cutter in cutters[1:]:
            swept_volume = swept_volume.fuse(cutter)
        swept_volume = swept_volume.removeSplitter()
        next_stock = current_stock.cut(swept_volume).removeSplitter()
        removed = current_stock.cut(next_stock).removeSplitter()
        results.append(RemovalPass(
            previous_depth, float(depth), removed, next_stock
        ))
        current_stock = next_stock
        previous_depth = float(depth)

    return RemovalSimulation(tuple(results), current_stock)
