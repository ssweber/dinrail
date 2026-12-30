"""Write a scene as SVG, full size: one unit is 1 mm."""

from __future__ import annotations

import re
from html import escape

from ._scene import MARKS, STYLES, Circle, Line, Rect, Scene, Shape, Style, Text

# What an XML file can't hold, not even escaped.
_BAD = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def as_svg(scene: Scene) -> str:
    wide, high = _n(scene.width), _n(scene.height)
    return "\n".join(
        [
            f'<svg xmlns="http://www.w3.org/2000/svg" class="dinrail" width="{wide}mm" height="{high}mm" '
            f'viewBox="{_n(scene.x)} {_n(scene.y)} {wide} {high}">',
            f"<style>{_css()}</style>",
            *(_shape(shape) for shape in scene.shapes),
            "</svg>",
            "",
        ]
    )


def _css() -> str:
    """Every rule is for a dinrail drawing only, so it changes nothing else on a page that has one."""
    rules = [f".dinrail .{name} {{ {_look(style)} }}" for name, style in STYLES.items()]
    font = "font-family: Arial, Helvetica, sans-serif"
    return "\n".join(
        [
            *rules,
            *(
                f".dinrail .{k} {{ stroke: {m.stroke}; stroke-width: {_n(m.width)} }}"
                for k, m in MARKS.items()
            ),
            f".dinrail text {{ {font}; text-anchor: middle; dominant-baseline: central }}",
        ]
    )


def _look(style: Style) -> str:
    look = f"fill: {style.fill or 'none'}"
    if style.stroke:
        look += f"; stroke: {style.stroke}; stroke-width: {_n(style.width)}"
    if style.dash:
        look += f"; stroke-dasharray: {' '.join(_n(d) for d in style.dash)}"
    if style.bold:
        look += "; font-weight: bold"
    if style.see_through:
        look += "; opacity: 0.5"
    return look


def _shape(shape: Shape) -> str:
    name = f'class="{shape.style}"'
    match shape:
        case Rect(style, x, y, width, height, mark):
            name = f'class="{style} {mark}"' if mark else name
            size = f'width="{_n(width)}" height="{_n(height)}"'
            if shape.radius:
                size += f' rx="{_n(shape.radius)}"'
            return f'<rect {name} x="{_n(x)}" y="{_n(y)}" {size}/>'
        case Line(_, ((x1, y1), (x2, y2))):
            return f'<line {name} x1="{_n(x1)}" y1="{_n(y1)}" x2="{_n(x2)}" y2="{_n(y2)}"/>'
        case Line(_, points):
            return f'<polyline {name} points="{" ".join(f"{_n(x)},{_n(y)}" for x, y in points)}"/>'
        case Circle(_, x, y, radius):
            return f'<circle {name} cx="{_n(x)}" cy="{_n(y)}" r="{_n(radius)}"/>'
        case Text():
            return _text(shape, name)


def _text(t: Text, name: str) -> str:
    x, y = _n(t.x), _n(t.y)
    more = f' style="text-anchor: {t.anchor}"' if t.anchor != "middle" else ""
    if t.halo:
        # Wide enough to hide a line behind the spaces too.
        # Round, or else the corners of the letters have spikes that cut what is near them.
        more += f' stroke="{STYLES[t.over].fill}" stroke-width="{_n(0.62 * t.size)}" stroke-linejoin="round"'
        more += ' paint-order="stroke"'
    if t.turned:
        more += f' transform="rotate(-90 {x} {y})"'
    text = escape(_BAD.sub("\ufffd", t.text))
    return f'<text {name} x="{x}" y="{y}" font-size="{_n(t.size)}"{more}>{text}</text>'


def _n(value: float) -> str:
    text = f"{value:.3f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text
