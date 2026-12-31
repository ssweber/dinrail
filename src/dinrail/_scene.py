"""Plain shapes in mm, y down. `_draw` makes them, and each output format writes them its own way."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Literal

Point = tuple[float, float]
NARROW = 0.82  # the width of a narrow letter, as a share of the usual one


@dataclass(frozen=True)
class Style:
    """How a shape looks. The width and the dashes are shares of the `em` of the scene, as the sizes of
    the texts are, so that a large panel and a small one print with the same pens.
    """

    stroke: str = ""
    width: float = 0.0
    fill: str = ""
    dash: tuple[float, ...] = ()
    bold: bool = False
    narrow: bool = False  # each letter has `NARROW` of its usual width
    see_through: bool = False  # half of what is behind it shows

    def at(self, em: float) -> Style:
        """The style in mm."""
        return replace(self, width=self.width * em, dash=tuple(d * em for d in self.dash))


# With a tag at 8 points, they are the pens of ferrule: 1.08, 0.72 and 0.48 points, and a thinner one.
# They grow with the text, as in larger print.
THICK, LINE, THIN, HAIR = 0.135, 0.09, 0.06, 0.045
BLACK, GRAY, FAINT, WHITE = "#000", "#8a8a8a", "#c8c8c8", "#fff"
DUCT = "#ececec"
RED, ORANGE = "#c00000", "#b45000"  # only for what is wrong

STYLES = {
    "paper": Style(fill=WHITE),
    "panel": Style(BLACK, THICK),
    "margin": Style(GRAY, HAIR, dash=(0.5, 0.35)),
    "bolt": Style(BLACK, THIN, WHITE),
    "duct": Style(BLACK, THIN, DUCT),
    "rail": Style(BLACK, THIN, WHITE),
    "bend": Style(BLACK, HAIR),
    "device": Style(BLACK, LINE, WHITE),
    "outline": Style(BLACK, LINE),
    "unit": Style(BLACK, HAIR),
    "look": Style(GRAY, HAIR),
    "look-front": Style(GRAY, HAIR, WHITE),
    "center": Style(BLACK, HAIR, dash=(1.2, 0.26, 0.26, 0.26)),
    "hole": Style(BLACK, THIN),
    "dim": Style(BLACK, THIN),
    "arrow": Style(fill=BLACK),
    "bar": Style(BLACK, THIN, BLACK),
    "grid": Style(BLACK, THIN),  # of a table
    "low": Style(ORANGE, THIN),
    "low-arrow": Style(fill=ORANGE),
    "wrong": Style(RED, THIN),  # as "low", for an error
    "wrong-arrow": Style(fill=RED),
    "keep": Style(BLACK, HAIR, dash=(0.35, 0.26)),
    "latch": Style(GRAY, HAIR, dash=(0.35, 0.26)),  # unlike a cutout, so that nobody cuts it
    "behind": Style(FAINT, HAIR),
    "behind-tag": Style(fill="#aaa"),
    "cutout": Style(BLACK, THIN, dash=(0.3, 0.2)),
    "cutout-center": Style(BLACK, THIN),
    "origin": Style(BLACK, THIN, WHITE),
    "outside": Style(fill="#f6b8b8", see_through=True),
    "error-banner": Style(fill=RED),
    "warning-banner": Style(fill=ORANGE),
    "mask": Style(fill=WHITE),  # hides the lines behind a text
    "mask-duct": Style(fill=DUCT),
    "tag": Style(fill=BLACK, narrow=True),
    "narrow": Style(fill=BLACK, narrow=True),  # a detail with little room
    "size": Style(fill=BLACK),
    "detail": Style(fill=BLACK),
    "text": Style(fill=BLACK),
    "head": Style(fill=BLACK, bold=True),
    "low-size": Style(fill=ORANGE, bold=True),
    "wrong-size": Style(fill=RED, bold=True),
    "error-text": Style(fill=RED, bold=True),
    "banner-text": Style(fill=WHITE, bold=True),
}
Mark = Literal["", "error", "warning"]
MARKS = {"error": Style(RED, THICK), "warning": Style(ORANGE, THICK)}  # a marked outline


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


Shape = Rect | Line | Circle | Text


@dataclass(frozen=True)
class Scene:
    """The shapes, from back to front, and the part of the plane that they cover."""

    x: float
    y: float
    width: float
    height: float
    shapes: tuple[Shape, ...]
    em: float  # the usual size of a text, which every pen is a share of


def shifted(shape: Shape, x: float, y: float) -> Shape:
    if isinstance(shape, Line):
        return replace(shape, points=tuple((x + u, y + v) for u, v in shape.points))
    return replace(shape, x=x + shape.x, y=y + shape.y)
