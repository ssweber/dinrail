"""Write a scene as DXF, full size, in the unit of the panel. It needs `dinrail[dxf]`.

0,0 is the top left corner of the panel or the door, where the numbers on the sheet start. y is up in
a DXF, so what is on the panel has a y below 0. Each kind of thing has a layer. CUTOUTS has only what
is cut.

It is the drawing in lines. The fills are left out, so a rail shows through its devices. A line that
the SVG hides behind a number has a gap there.
"""

from __future__ import annotations

import io
from collections.abc import Iterable, Iterator

from ._helvetica import width
from ._parts import UNITS, LayoutError
from ._scene import STYLES, Circle, Line, Point, Rect, Scene, Shape, Text

UNIT_CODES = {"in": 1, "mm": 4}  # as in the $INSUNITS of a DXF
WINDOW = 1.5  # the width of the window of a CAD program, as a share of its height
CAPITAL = 0.716  # the height of a capital letter of Arial, as a share of the size of the text
BLUE = 150  # it shows on black and on white. 5, the plain blue, is hard to read on black
# Each layer, with its color by number and its styles.
LAYERS: dict[str, tuple[int, tuple[str, ...]]] = {
    "PANEL": (7, ("panel",)),
    "MARGIN": (8, ("margin", "outside")),
    "HOLES": (BLUE, ("hole", "bolt")),
    "CUTOUTS": (BLUE, ("cutout",)),
    "DUCT": (8, ("duct",)),
    "RAILS": (32, ("rail", "bend")),
    "CENTERLINES": (1, ("center", "cutout-center")),
    "DEVICES": (7, ("device", "outline", "unit")),
    "DETAILS": (9, ("look", "look-front")),
    "KEEP_CLEAR": (8, ("keep", "latch")),
    "BEHIND": (9, ("behind", "behind-tag")),
    "DIMENSIONS": (BLUE, ("dim", "arrow", "size", "origin", "low", "low-arrow", "low-size")),
    "TAGS": (7, ("tag", "detail")),
    "SHEET": (
        7,
        (
            *("text", "head", "grid", "bar"),
            *("error-text", "error-banner", "warning-banner", "banner-text"),
        ),
    ),
}
RED, ORANGE = 1, 30
COLORS = {
    **{"error-text": RED, "error-banner": RED, "banner-text": RED, "outside": RED},
    **{"warning-banner": ORANGE, "low": ORANGE, "low-arrow": ORANGE, "low-size": ORANGE},
}
MARK_COLORS = {"error": RED, "warning": ORANGE}
LAYER_OF = {style: layer for layer, (_, styles) in LAYERS.items() for style in styles}


def as_dxf(scene: Scene, units: str) -> bytes:
    try:
        from ezdxf import options
    except ImportError:
        raise LayoutError('A DXF needs one more package: pip install "dinrail[dxf]"') from None

    before = options.write_fixed_meta_data_for_testing
    options.write_fixed_meta_data_for_testing = True  # no dates, so that it is always the same
    try:
        return _written(scene, units)
    finally:
        options.write_fixed_meta_data_for_testing = before


def _written(scene: Scene, units: str) -> bytes:
    import ezdxf
    from ezdxf.enums import TextEntityAlignment as Align

    unit = UNITS[units]
    doc = ezdxf.new("R2010", units=UNIT_CODES[units])
    space = doc.modelspace()
    doc.styles.add("DINRAIL", font="arial.ttf")
    doc.styles.add("DINRAIL_BOLD", font="arialbd.ttf")
    for name, dash in (("DINRAIL_DASHED", "keep"), ("DINRAIL_CENTER", "center")):
        dashes = STYLES[dash].at(scene.em).dash
        steps = [d / unit * (-1 if i % 2 else 1) for i, d in enumerate(dashes)]
        doc.linetypes.add(name, [sum(map(abs, steps)), *steps])
    lines = {"CENTERLINES": "DINRAIL_CENTER"}
    lines |= dict.fromkeys(("MARGIN", "KEEP_CLEAR"), "DINRAIL_DASHED")
    for name, (color, _) in LAYERS.items():
        doc.layers.add(name, color=color, linetype=lines.get(name, "CONTINUOUS"))

    def at(x: float, y: float) -> tuple[float, float]:
        return round(x / unit, 6), round(-y / unit, 6) + 0.0

    seen: set[object] = set()  # the outline of a device can be there twice
    for shape in _broken(scene.shapes):
        if shape.style == "paper":
            continue
        layer: dict[str, str | int] = {"layer": _layer(shape)}
        if color := COLORS.get(shape.style):
            layer["color"] = color
        if isinstance(shape, Rect) and shape.mark:
            layer["color"] = MARK_COLORS[shape.mark]
        match shape:
            case Rect(_, x, y, wide, high):
                corners = [at(x, y), at(x + wide, y), at(x + wide, y + high), at(x, y + high)]
                if (key := (*layer.values(), *corners)) not in seen:
                    space.add_lwpolyline(corners, close=True, dxfattribs=layer)
                seen.add(key)
            case Line(_, points):
                filled = bool(STYLES[shape.style].fill)  # an arrow
                space.add_lwpolyline([at(*p) for p in points], close=filled, dxfattribs=layer)
            case Circle(_, x, y, radius):
                space.add_circle(at(x, y), round(radius / unit, 6), dxfattribs=layer)
            case Text():
                align = {
                    "start": Align.MIDDLE_LEFT,
                    "middle": Align.MIDDLE_CENTER,
                    "end": Align.MIDDLE_RIGHT,
                }[shape.anchor]
                font = "DINRAIL_BOLD" if STYLES[shape.style].bold else "DINRAIL"
                space.add_text(
                    shape.text,
                    height=CAPITAL * shape.size / unit,
                    rotation=90 if shape.turned else 0,
                    dxfattribs={**layer, "style": font},
                ).set_placement(at(shape.x, shape.y), align=align)

    # Without a view and a size, a CAD program can open the drawing as a dot.
    left, low = at(scene.x, scene.y + scene.height)
    right, top = at(scene.x + scene.width, scene.y)
    space.reset_extents((left, low, 0), (right, top, 0))
    space.reset_limits((left, low), (right, top))
    high = max(top - low, (right - left) / WINDOW)
    doc.set_modelspace_vport(high, ((left + right) / 2, (low + top) / 2))

    # ezdxf adds these from a set, and the order of a set changes from run to run.
    for name in sorted(doc.entitydb.dxf_types_in_use()):
        doc.classes.add_class(name)
    out = io.StringIO()
    doc.write(out)
    return out.getvalue().encode("utf-8")


def _broken(shapes: Iterable[Shape]) -> Iterator[Shape]:
    """The shapes, with a gap in each straight line where a text hides it."""
    shapes = tuple(shapes)
    boxes = [(i, _around(s)) for i, s in enumerate(shapes) if isinstance(s, Text) and s.halo]
    for i, shape in enumerate(shapes):
        if isinstance(shape, Line) and len(shape.points) == 2:
            pieces = [shape.points]
            for _, box in (b for b in boxes if b[0] > i):
                pieces = [left for piece in pieces for left in _outside(piece, box)]
            yield from (Line(shape.style, piece) for piece in pieces)
        else:
            yield shape


def _around(t: Text) -> tuple[float, float, float, float]:
    """The left, top, right and bottom of a text, with a little room."""
    long, room, half = width(t.text, STYLES[t.style].bold) * t.size, 0.3 * t.size, 0.5 * t.size
    before = {"start": 0.0, "middle": 0.5, "end": 1.0}[t.anchor] * long
    first, last = -before - room, long - before + room
    if t.turned:  # it reads from the bottom up
        return t.x - half, t.y - last, t.x + half, t.y - first
    return t.x + first, t.y - half, t.x + last, t.y + half


def _outside(
    line: tuple[Point, ...], box: tuple[float, float, float, float]
) -> list[tuple[Point, ...]]:
    """What is left of a level or an upright line outside a box."""
    (x1, y1), (x2, y2) = line
    left, top, right, bottom = box
    if y1 == y2 and top < y1 < bottom:
        low, high = sorted((x1, x2))
        ends = [(low, min(high, left)), (max(low, right), high)]
        return [((a, y1), (b, y1)) for a, b in ends if a < b]
    if x1 == x2 and left < x1 < right:
        low, high = sorted((y1, y2))
        ends = [(low, min(high, top)), (max(low, bottom), high)]
        return [((x1, a), (x1, b)) for a, b in ends if a < b]
    return [line]


def _layer(shape: Shape) -> str:
    if isinstance(shape, Rect) and shape.style == "bolt":
        return "SHEET"  # a white part of the scale bar
    return LAYER_OF[shape.style]
