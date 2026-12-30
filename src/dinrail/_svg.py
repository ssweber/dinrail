"""Draw a layout as SVG, full size: one unit is 1 mm.

The dimensions are ordinates from the panel's top left corner. Rails and ducts have theirs at the
left and at the top, and the holes of the parts that are screwed to the panel at the right and at
the bottom.
"""

from __future__ import annotations

from html import escape

from ._arrange import Layout, Placed
from ._lists import cut_of, holes_of, number
from ._tree import Device, Duct, Rail, Site

AROUND = 8.0
TEXT = 5.0  # the height of a dimension
STEP = 6.5  # between two dimensions
JOG = 12.0  # from the panel to a dimension
BAND = 78.0  # for the dimensions of the rails and ducts
HOLES = 42.0  # for those of the holes
STYLE = """
.panel { fill: #fff; stroke: #000; stroke-width: 0.8 }
.margin { fill: none; stroke: #999; stroke-width: 0.25; stroke-dasharray: 3 2 }
.bolt { fill: #fff; stroke: #000; stroke-width: 0.4 }
.duct { fill: #d9dbdf; stroke: #666; stroke-width: 0.35 }
.rail { fill: #efe9d2; stroke: #998; stroke-width: 0.25 }
.device { fill: #fff; stroke: #000; stroke-width: 0.45 }
.wrong { stroke: #c00; stroke-width: 0.9 }
.unit { stroke: #000; stroke-width: 0.15 }
.line { stroke: #c00; stroke-width: 0.25; stroke-dasharray: 8 1.5 1.5 1.5 }
.hole { stroke: #06c; stroke-width: 0.35 }
.dim { fill: none; stroke: #06c; stroke-width: 0.2 }
text { font-family: Arial, Helvetica, sans-serif; text-anchor: middle; dominant-baseline: central }
.size { fill: #06c }
.length { fill: #333 }
""".strip()

Ordinate = tuple[float, str]


def draw(layout: Layout) -> str:
    panel = layout.panel
    right = max([panel.width, *(p.x + p.width for p in layout.placed)])
    bottom = max([panel.height, *(p.y + p.height for p in layout.placed)])
    drilled = any(holes_of(p) for p in layout.placed)
    left, after = BAND + AROUND, (HOLES if drilled else 0) + AROUND
    wide, high = _n(right + left + after), _n(bottom + left + after)
    m = panel.margin
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{wide}mm" height="{high}mm" '
        f'viewBox="{_n(-left)} {_n(-left)} {wide} {high}">',
        f"<style>{STYLE}</style>",
        _rect("panel", 0, 0, panel.width, panel.height),
        _rect("margin", m, m, panel.width - 2 * m, panel.height - 2 * m),
    ]
    wrong = {f.site for f in layout.findings if f.level != "info"}
    for kind in (Duct, Rail):
        for p in layout.placed:
            if isinstance(p.item, kind):
                out.append(_rect(_class(p, wrong), p.x, p.y, p.width, p.height))
                if isinstance(p.item, Duct):
                    out.append(_duct_text(layout, p, p.item))
    for x, y in panel.bolts:
        out.append(f'<circle class="bolt" cx="{_n(x)}" cy="{_n(y)}" r="{_n(panel.hole / 2)}"/>')
    for p in layout.placed:
        if isinstance(p.item, Device):
            out += _device(p, p.item, wrong)
            for x, y in holes_of(p):
                out += [_line("hole", x - 3, y, x + 3, y), _line("hole", x, y - 3, x, y + 3)]
    for p in layout.placed:
        if p.line is not None:
            ends = (
                (p.line, p.y, p.line, p.y + p.height)
                if p.vertical
                else (p.x, p.line, p.x + p.width, p.line)
            )
            out.append(_line("line", *ends))
    out += _dimensions(layout, right, bottom)
    return "\n".join([*out, "</svg>", ""])


def _dimensions(layout: Layout, right: float, bottom: float) -> list[str]:
    lines: tuple[set[Ordinate], set[Ordinate]] = (set(), set())
    drilled: tuple[set[Ordinate], set[Ordinate]] = (set(), set())
    for p in layout.placed:
        if isinstance(p.item, Duct):
            middle = p.x + p.width / 2 if p.vertical else p.y + p.height / 2
            lines[not p.vertical].add((middle, f"{number(layout, middle)} duct"))
        elif isinstance(p.item, Rail) and p.line is not None:
            size = f"{p.item.type}, cut {number(layout, cut_of(layout, p))}"
            lines[not p.vertical].add((p.line, f"{number(layout, p.line)} rail {size}"))
        elif isinstance(p.item, Device):
            for x, y in holes_of(p):
                drilled[0].add((x, f"{number(layout, x)} {p.item.tag}"))
                drilled[1].add((y, f"{number(layout, y)} {p.item.tag}"))
    unit = "inches" if layout.panel.units == "in" else "mm"
    note = f"Dimensions in {unit}, from the top left corner of the panel"
    out = [f'<text class="size" x="0" y="{_n(-BAND)}" font-size="{TEXT}" {_START}>{note}</text>']
    for at, spot, text in _spread(lines[1]):
        out.append(_path((0, at), (-JOG / 2, at), (-JOG, spot)))
        out.append(_size_text(-JOG - 1, spot, text, _END))
    for at, spot, text in _spread(lines[0]):
        out.append(_path((at, 0), (at, -JOG / 2), (spot, -JOG)))
        out.append(_size_text(spot, -JOG - 1, text, _START, turn=True))
    for at, spot, text in _spread(drilled[1]):
        out.append(_path((right, at), (right + JOG / 2, at), (right + JOG, spot)))
        out.append(_size_text(right + JOG + 1, spot, text, _START))
    for at, spot, text in _spread(drilled[0]):
        out.append(_path((at, bottom), (at, bottom + JOG / 2), (spot, bottom + JOG)))
        out.append(_size_text(spot, bottom + JOG + 1, text, _END, turn=True))
    return out


_START = 'style="text-anchor: start"'
_END = 'style="text-anchor: end"'


def _spread(ordinates: set[Ordinate]) -> list[tuple[float, float, str]]:
    """Give each ordinate a spot for its text, and keep the texts apart."""
    out: list[tuple[float, float, str]] = []
    for at, text in sorted(ordinates):
        spot = max(at, out[-1][1] + STEP) if out else at
        out.append((at, spot, text))
    return out


def _size_text(x: float, y: float, text: str, anchor: str, *, turn: bool = False) -> str:
    spin = f' transform="rotate(-90 {_n(x)} {_n(y)})"' if turn else ""
    return (
        f'<text class="size" x="{_n(x)}" y="{_n(y)}" font-size="{TEXT}" {anchor}{spin}>'
        f"{escape(text)}</text>"
    )


def _duct_text(layout: Layout, p: Placed, duct: Duct) -> str:
    x, y = p.x + p.width / 2, p.y + p.height / 2
    text = f"{duct.size}, cut {number(layout, cut_of(layout, p))}"
    if p.shortened:
        text += f", starts at {number(layout, p.y if p.vertical else p.x)}"
    size = min(
        TEXT, 0.8 * duct.width, 0.9 * (p.height if p.vertical else p.width) / (0.55 * len(text))
    )
    spin = f' transform="rotate(-90 {_n(x)} {_n(y)})"' if p.vertical else ""
    return f'<text class="length" x="{_n(x)}" y="{_n(y)}" font-size="{_n(size)}"{spin}>{escape(text)}</text>'


def _class(p: Placed, wrong: set[Site]) -> str:
    return type(p.item).__name__.lower() + (" wrong" if p.item.site in wrong else "")


def _device(p: Placed, device: Device, wrong: set[Site]) -> list[str]:
    out = [_rect(_class(p, wrong), p.x, p.y, p.width, p.height)]
    for i in range(1, device.count):
        if p.vertical:
            y = p.y + p.height * i / device.count
            out.append(_line("unit", p.x, y, p.x + p.width, y))
        else:
            x = p.x + p.width * i / device.count
            out.append(_line("unit", x, p.y, x, p.y + p.height))
    # The tag turns if the device is higher than wide, and shrinks to fit.
    turn = p.width < p.height and p.width < 7 * len(device.tag) * 0.6
    room, depth = (p.height, p.width) if turn else (p.width, p.height)
    size = min(7.0, 0.9 * room / (0.62 * max(1, len(device.tag))), 0.8 * depth)
    # Off the centerline, so that the line doesn't cross the tag.
    x, y = p.x + p.width / 2, p.y + p.height * (0.5 if p.vertical else 0.25)
    spin = f' transform="rotate(-90 {_n(x)} {_n(y)})"' if turn else ""
    halo = ' stroke="#fff" stroke-width="1.5" paint-order="stroke"'
    out.append(
        f'<text x="{_n(x)}" y="{_n(y)}" font-size="{_n(size)}"{halo}{spin}>{escape(device.tag)}</text>'
    )
    return out


def _rect(name: str, x: float, y: float, width: float, height: float) -> str:
    return (
        f'<rect class="{name}" x="{_n(x)}" y="{_n(y)}" width="{_n(width)}" height="{_n(height)}"/>'
    )


def _line(name: str, x1: float, y1: float, x2: float, y2: float) -> str:
    return f'<line class="{name}" x1="{_n(x1)}" y1="{_n(y1)}" x2="{_n(x2)}" y2="{_n(y2)}"/>'


def _path(*points: tuple[float, float]) -> str:
    return f'<polyline class="dim" points="{" ".join(f"{_n(x)},{_n(y)}" for x, y in points)}"/>'


def _n(value: float) -> str:
    text = f"{value:.3f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text
