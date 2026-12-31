"""Write a scene as SVG, full size: one unit is 1 mm."""

from __future__ import annotations

import re
from html import escape

from ._scene import HALO, MARKS, STYLES, Circle, Line, Rect, Scene, Shape, Style, Text

# What an XML file can't hold, not even escaped.
FONT = "Arial, Helvetica, sans-serif"
_BAD = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def as_svg(scene: Scene) -> str:
    wide, high = _n(scene.width), _n(scene.height)
    return "\n".join(
        [
            f'<svg xmlns="http://www.w3.org/2000/svg" class="dinrail {_name(scene.em)}" width="{wide}mm" height="{high}mm" '
            f'viewBox="{_n(scene.x)} {_n(scene.y)} {wide} {high}">',
            f"<style>{_css(scene.em)}</style>",
            *(_shape(shape, scene.em) for shape in scene.shapes),
            "</svg>",
            "",
        ]
    )


def as_part(scene: Scene) -> str:
    """The shapes alone, for inside the SVG of another tool. Each one states every property that it
    relies on, because the rules of that SVG apply here too, and a style of its own beats them.
    """
    return "\n".join(_shape(shape, scene.em, inline=True) for shape in scene.shapes)


def _name(em: float) -> str:
    return f"dinrail-{_n(em).replace('.', '-')}"


def _css(em: float) -> str:
    """Every rule is for a dinrail drawing with these pens only, so it changes nothing else on a page
    that has one, such as a drawing of a larger panel.
    """
    own = f".{_name(em)}"
    rules = [f"{own} .{name} {{ {_look(style.at(em))} }}" for name, style in STYLES.items()]
    font = f"font-family: {FONT}"
    return "\n".join(
        [
            *rules,
            *(
                f"{own} .{k} {{ stroke: {m.stroke}; stroke-width: {_n(m.width * em)} }}"
                for k, m in MARKS.items()
            ),
            f"{own} text {{ {font}; text-anchor: middle; dominant-baseline: central }}",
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


def _inline(shape: Shape, em: float) -> str:
    style = STYLES[shape.style].at(em)
    pen = MARKS[shape.mark].at(em) if isinstance(shape, Rect) and shape.mark else style
    stroke, wide, join = pen.stroke, pen.width, "miter"
    if isinstance(shape, Text):
        halo = shape.halo
        stroke, wide, join = (
            (STYLES[shape.over].fill, HALO * shape.size, "round") if halo else ("", 0, join)
        )
    look = {
        "fill": style.fill or "none",
        "stroke": stroke or "none",
        "stroke-width": _n(wide),
        "stroke-dasharray": " ".join(_n(d) for d in style.dash) or "none",
        "stroke-dashoffset": "0",
        "stroke-opacity": "1",
        "fill-opacity": "1",
        "stroke-linecap": "butt",
        "stroke-linejoin": join,
        "stroke-miterlimit": "4",
        "opacity": "0.5" if style.see_through else "1",
    }
    if isinstance(shape, Text):
        look |= {
            "paint-order": "stroke",
            "font-family": FONT,
            "font-size": f"{_n(shape.size)}px",
            "font-weight": "bold" if style.bold else "normal",
            "font-style": "normal",
            "font-variant": "normal",
            "font-stretch": "normal",
            "letter-spacing": "normal",
            "word-spacing": "normal",
            "text-anchor": shape.anchor,
            "dominant-baseline": "central",
        }
    return "; ".join(f"{name}: {value}" for name, value in look.items())


def _shape(shape: Shape, em: float, inline: bool = False) -> str:
    name = f'style="{_inline(shape, em)}"' if inline else f'class="{shape.style}"'
    match shape:
        case Rect(style, x, y, width, height, mark):
            name = f'class="{style} {mark}"' if mark and not inline else name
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
            return _text(shape, name, inline)


def _text(t: Text, name: str, inline: bool) -> str:
    x, y, more = _n(t.x), _n(t.y), ""
    if not inline:
        more = f' font-size="{_n(t.size)}"'
        if t.anchor != "middle":
            more += f' style="text-anchor: {t.anchor}"'
    if t.halo and not inline:
        # Wide enough to hide a line behind the spaces too.
        # Round, or else the corners of the letters have spikes that cut what is near them.
        more += f' stroke="{STYLES[t.over].fill}" stroke-width="{_n(HALO * t.size)}" stroke-linejoin="round"'
        more += ' paint-order="stroke"'
    if t.turned:
        more += f' transform="rotate(-90 {x} {y})"'
    text = escape(_BAD.sub("\ufffd", t.text))
    return f'<text {name} x="{x}" y="{y}"{more}>{text}</text>'


def _n(value: float) -> str:
    text = f"{value:.3f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text
