"""Draw a layout as SVG, full size: one unit is 1 mm."""

from __future__ import annotations

from html import escape

from ._arrange import Layout, Placed
from ._tree import Device, Duct, Rail

AROUND = 10.0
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
text { font-family: Arial, Helvetica, sans-serif; text-anchor: middle; dominant-baseline: central }
""".strip()


def draw(layout: Layout) -> str:
    panel = layout.panel
    right = max([panel.width, *(p.x + p.width for p in layout.placed)]) + AROUND
    bottom = max([panel.height, *(p.y + p.height for p in layout.placed)]) + AROUND
    wide, high = _n(right + AROUND), _n(bottom + AROUND)
    m = panel.margin
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{wide}mm" height="{high}mm" '
        f'viewBox="{_n(-AROUND)} {_n(-AROUND)} {wide} {high}">',
        f"<style>{STYLE}</style>",
        _rect("panel", 0, 0, panel.width, panel.height),
        _rect("margin", m, m, panel.width - 2 * m, panel.height - 2 * m),
    ]
    wrong = {f.site for f in layout.findings if f.level != "info"}
    for kind in (Duct, Rail):
        for p in layout.placed:
            if isinstance(p.item, kind):
                out.append(_rect(_class(p, wrong), p.x, p.y, p.width, p.height))
    for x, y in panel.bolts:
        out.append(f'<circle class="bolt" cx="{_n(x)}" cy="{_n(y)}" r="{_n(panel.hole / 2)}"/>')
    for p in layout.placed:
        if isinstance(p.item, Device):
            out += _device(p, p.item, wrong)
    for p in layout.placed:
        if p.line is not None:
            ends = (
                (p.line, p.y, p.line, p.y + p.height)
                if p.vertical
                else (p.x, p.line, p.x + p.width, p.line)
            )
            out.append(_line("line", *ends))
    return "\n".join([*out, "</svg>", ""])


def _class(p: Placed, wrong: set) -> str:
    return type(p.item).__name__.lower() + (" wrong" if p.item.site in wrong else "")


def _device(p: Placed, device: Device, wrong: set) -> list[str]:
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


def _n(value: float) -> str:
    text = f"{value:.3f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text
