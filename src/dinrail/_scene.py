"""Plain shapes in mm, y down. `_draw` makes them, and each output format writes them its own way."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Literal

Point = tuple[float, float]


@dataclass(frozen=True)
class Style:
    stroke: str = ""
    width: float = 0.0
    fill: str = ""
    dash: tuple[float, ...] = ()
    bold: bool = False
    see_through: bool = False  # half of what is behind it shows


STYLES = {
    "paper": Style(fill="#fff"),
    "panel": Style("#000", 1.4),
    "margin": Style("#777", 0.35, dash=(4, 3)),
    "bolt": Style("#000", 0.6, "#fff"),
    "duct": Style("#555", 0.5, "#d9dbdf"),
    "rail": Style("#776", 0.4, "#e6dcb8"),
    "device": Style("#000", 0.7, "#fff"),
    "outline": Style("#000", 0.7),
    "unit": Style("#000", 0.2),
    "look": Style("#9298a1", 0.3),
    "look-dark": Style("#9298a1", 0.3, "#e6e8ec"),
    "center": Style("#c00", 0.3, dash=(10, 2, 2, 2)),
    "hole": Style("#04a", 0.6),
    "dim": Style("#04a", 0.35),
    "bar": Style("#000", 0.5, "#000"),
    "rule": Style("#000", 0.35),
    "low": Style("#b45000", 0.8),
    "keep": Style("#777", 0.35, dash=(1.5, 1.5)),
    "behind": Style("#c4c8ce", 0.35),
    "behind-tag": Style(fill="#a9aeb6"),
    "cutout": Style("#04a", 0.6, dash=(3, 2)),
    "cutout-center": Style("#04a", 0.6),
    "origin": Style("#04a", 0.5, "#fff"),
    "outside": Style(fill="#f6b8b8", see_through=True),
    "error-banner": Style(fill="#c00000"),
    "warning-banner": Style(fill="#b45000"),
    "tag": Style(fill="#000", bold=True),
    "size": Style(fill="#04a", bold=True),
    "detail": Style(fill="#333"),
    "text": Style(fill="#000"),
    "head": Style(fill="#000", bold=True),
    "low-size": Style(fill="#b45000", bold=True),
    "error-text": Style(fill="#c00000", bold=True),
    "banner-text": Style(fill="#fff", bold=True),
}
Mark = Literal["", "error", "warning"]
MARKS = {"error": Style("#c00000", 1.6), "warning": Style("#b45000", 1.4)}  # a marked outline


@dataclass(frozen=True)
class Rect:
    style: str
    x: float
    y: float
    width: float
    height: float
    mark: Mark = ""
    radius: float = 0.0  # of its corners


@dataclass(frozen=True)
class Line:
    style: str
    points: tuple[Point, ...]


@dataclass(frozen=True)
class Circle:
    style: str
    x: float
    y: float
    radius: float


@dataclass(frozen=True)
class Text:
    """A line of text. `anchor` says which point of it is at x, y, and it is centered on its height."""

    style: str
    x: float
    y: float
    text: str
    size: float
    anchor: Literal["start", "middle", "end"] = "middle"
    turned: bool = False  # a quarter turn, to read from the bottom up
    halo: bool = False  # hides the lines around the letters
    over: str = "paper"  # the style whose fill the halo has


HALO = 0.62  # the width of the line around the letters, as a share of their size

Shape = Rect | Line | Circle | Text


@dataclass(frozen=True)
class Scene:
    """The shapes, from back to front, and the part of the plane that they cover."""

    x: float
    y: float
    width: float
    height: float
    shapes: tuple[Shape, ...]


def shifted(shape: Shape, x: float, y: float) -> Shape:
    if isinstance(shape, Line):
        return replace(shape, points=tuple((x + u, y + v) for u, v in shape.points))
    return replace(shape, x=x + shape.x, y=y + shape.y)
