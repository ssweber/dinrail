"""Draw a layout as plain shapes, full size.

The dimensions are ordinates from the panel's top left corner. Rails and ducts have theirs at the
left and at the top, and the holes of the parts that are screwed to the panel at the right and at
the bottom.
"""

from __future__ import annotations

from ._layout import Item, Layout, Placed
from ._lists import cut_of, holes_of, number
from ._scene import Circle, Line, Rect, Scene, Shape, Text
from ._tree import Device, Duct, Rail

AROUND = 8.0
TEXT = 5.0  # the height of a dimension
STEP = 6.5  # between two dimensions
JOG = 12.0  # from the panel to a dimension
BAND = 78.0  # for the dimensions of the rails and ducts
HOLES = 42.0  # for those of the holes

Ordinate = tuple[float, str]


def scene_of(layout: Layout) -> Scene:
    panel = layout.panel
    right = max([panel.width, *(p.x + p.width for p in layout.placed)])
    bottom = max([panel.height, *(p.y + p.height for p in layout.placed)])
    drilled = any(holes_of(p) for p in layout.placed)
    left, after = BAND + AROUND, (HOLES if drilled else 0) + AROUND
    m = panel.margin
    out: list[Shape] = [
        Rect("panel", 0, 0, panel.width, panel.height),
        Rect("margin", m, m, panel.width - 2 * m, panel.height - 2 * m),
    ]
    wrong = {i for f in layout.findings if f.level != "info" for i in f.items}
    for kind in (Duct, Rail):
        for p in layout.placed:
            if isinstance(p.item, kind):
                out.append(_body(p, wrong))
                if isinstance(p.item, Duct):
                    out.append(_duct_text(layout, p, p.item))
    for x, y in panel.bolts:
        out.append(Circle("bolt", x, y, panel.hole / 2))
    for p in layout.placed:
        if isinstance(p.item, Device):
            out += _device(p, p.item, wrong)
            for x, y in holes_of(p):
                out.append(Line("hole", ((x - 3, y), (x + 3, y))))
                out.append(Line("hole", ((x, y - 3), (x, y + 3))))
    for p in layout.placed:
        if p.line is not None:
            if p.vertical:
                ends = ((p.line, p.y), (p.line, p.y + p.height))
            else:
                ends = ((p.x, p.line), (p.x + p.width, p.line))
            out.append(Line("line", ends))
    out += _dimensions(layout, right, bottom)
    return Scene(-left, -left, right + left + after, bottom + left + after, tuple(out))


def _dimensions(layout: Layout, right: float, bottom: float) -> list[Shape]:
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
    out: list[Shape] = [Text("size", 0, -BAND, note, TEXT, "start")]
    for at, spot, text in _spread(lines[1]):
        out.append(Line("dim", ((0, at), (-JOG / 2, at), (-JOG, spot))))
        out.append(Text("size", -JOG - 1, spot, text, TEXT, "end"))
    for at, spot, text in _spread(lines[0]):
        out.append(Line("dim", ((at, 0), (at, -JOG / 2), (spot, -JOG))))
        out.append(Text("size", spot, -JOG - 1, text, TEXT, "start", turned=True))
    for at, spot, text in _spread(drilled[1]):
        out.append(Line("dim", ((right, at), (right + JOG / 2, at), (right + JOG, spot))))
        out.append(Text("size", right + JOG + 1, spot, text, TEXT, "start"))
    for at, spot, text in _spread(drilled[0]):
        out.append(Line("dim", ((at, bottom), (at, bottom + JOG / 2), (spot, bottom + JOG))))
        out.append(Text("size", spot, bottom + JOG + 1, text, TEXT, "end", turned=True))
    return out


def _spread(ordinates: set[Ordinate]) -> list[tuple[float, float, str]]:
    """Give each ordinate a spot for its text, and keep the texts apart."""
    out: list[tuple[float, float, str]] = []
    for at, text in sorted(ordinates):
        spot = max(at, out[-1][1] + STEP) if out else at
        out.append((at, spot, text))
    return out


def _duct_text(layout: Layout, p: Placed, duct: Duct) -> Text:
    x, y = p.x + p.width / 2, p.y + p.height / 2
    text = f"{duct.size}, cut {number(layout, cut_of(layout, p))}"
    if p.shortened:
        text += f", starts at {number(layout, p.y if p.vertical else p.x)}"
    size = min(
        TEXT, 0.8 * duct.width, 0.9 * (p.height if p.vertical else p.width) / (0.55 * len(text))
    )
    return Text("length", x, y, text, size, turned=p.vertical)


def _body(p: Placed, wrong: set[Item]) -> Rect:
    kind = type(p.item).__name__.lower()
    return Rect(kind, p.x, p.y, p.width, p.height, wrong=p.item in wrong)


def _device(p: Placed, device: Device, wrong: set[Item]) -> list[Shape]:
    out: list[Shape] = [_body(p, wrong)]
    for i in range(1, device.count):
        if p.vertical:
            y = p.y + p.height * i / device.count
            out.append(Line("unit", ((p.x, y), (p.x + p.width, y))))
        else:
            x = p.x + p.width * i / device.count
            out.append(Line("unit", ((x, p.y), (x, p.y + p.height))))
    # The tag turns if the device is higher than wide, and shrinks to fit.
    turn = p.width < p.height and p.width < 7 * len(device.tag) * 0.6
    room, depth = (p.height, p.width) if turn else (p.width, p.height)
    size = min(7.0, 0.9 * room / (0.62 * max(1, len(device.tag))), 0.8 * depth)
    # Off the centerline, so that the line doesn't cross the tag.
    x, y = p.x + p.width / 2, p.y + p.height * (0.5 if p.vertical else 0.25)
    out.append(Text("tag", x, y, device.tag, size, turned=turn, halo=True))
    return out
