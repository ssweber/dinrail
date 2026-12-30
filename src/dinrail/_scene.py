"""Plain shapes in mm, y down. `_draw` makes them, and each output format writes them its own way."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Point = tuple[float, float]


@dataclass(frozen=True)
class Style:
    stroke: str = ""
    width: float = 0.0
    fill: str = ""
    dash: tuple[float, ...] = ()


STYLES = {
    "panel": Style("#000", 0.8, "#fff"),
    "margin": Style("#999", 0.25, dash=(3, 2)),
    "bolt": Style("#000", 0.4, "#fff"),
    "duct": Style("#666", 0.35, "#d9dbdf"),
    "rail": Style("#998", 0.25, "#efe9d2"),
    "device": Style("#000", 0.45, "#fff"),
    "unit": Style("#000", 0.15),
    "line": Style("#c00", 0.25, dash=(8, 1.5, 1.5, 1.5)),
    "hole": Style("#06c", 0.35),
    "dim": Style("#06c", 0.2),
    "tag": Style(fill="#000"),
    "size": Style(fill="#06c"),
    "length": Style(fill="#333"),
}
WRONG = Style("#c00", 0.9)  # the outline of a shape that a finding is about


@dataclass(frozen=True)
class Rect:
    style: str
    x: float
    y: float
    width: float
    height: float
    wrong: bool = False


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
    halo: bool = False  # white around the letters, over lines


Shape = Rect | Line | Circle | Text


@dataclass(frozen=True)
class Scene:
    """The shapes, from back to front, and the part of the plane that they cover."""

    x: float
    y: float
    width: float
    height: float
    shapes: tuple[Shape, ...]
