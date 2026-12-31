"""What every sheet has: arrows, tables, and lines of text. The sizes are shares of `em`."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from itertools import combinations
from typing import TypeVar

from ._helvetica import width as width_of
from ._lists import Row
from ._scene import STYLES, Circle, Line, Rect, Scene, Shape, Text

LETTER = 0.56  # the usual width of a letter, as a share of its size
# The sizes of the texts, as shares of `em`. With a tag at 11 points, they are 11, 10 and 9.
BIG, MID, SMALL = 1.0, 10 / 11, 9 / 11
PAD = 0.5  # beside a text in a table, as a share of `em`
BRACKET = "[x]"  # stands for the sign of an end bracket in a table
MOST = 3.0  # how much larger than usual the texts get at the most
TOUCH = 0.3  # mm that a text may be on the edge of a device or a duct
SPACE = 0.6  # between two texts on one line, as a share of their size

Box = tuple[float, float, float, float]  # left, top, right, bottom
P = TypeVar("P", bound="Paper")


class Paper:
    em: float
    out: list[Shape]

    def crossed(self, x: float, y: float, wide: float, high: float) -> None:
        """The sign of an end bracket."""
        right, bottom = x + wide, y + high
        self.out.append(Rect("device", x, y, wide, high))
        self.out.append(Line("unit", ((x, y), (right, bottom))))
        self.out.append(Line("unit", ((x, bottom), (right, y))))

    def span(self, style: str, a: tuple[float, float], b: tuple[float, float]) -> None:
        """A level or an upright line with an arrow at both ends."""
        self.out.append(Line(style, (a, b)))
        self.arrow(style, a, b)
        self.arrow(style, b, a)

    def arrow(self, style: str, tip: tuple[float, float], tail: tuple[float, float]) -> None:
        """The head of an arrow at the `tip` of a line, no longer than a part of the line."""
        x, y = tail[0] - tip[0], tail[1] - tip[1]
        length = abs(x) + abs(y)
        if not length:
            return
        share = min(0.6 * self.em, 0.45 * length) / length
        x, y = x * share, y * share
        sides = [(tip[0] + x + s * y / 5, tip[1] + y + s * x / 5) for s in (-1, 1)]
        name = "low-arrow" if style == "low" else "arrow"
        self.out.append(Line(name, (sides[0], tip, sides[1])))

    def draw(self, tables: bool) -> Scene:
        raise NotImplementedError

    def own_notes(self) -> list[str]:
        """What someone has to know, and can't see on the drawing."""
        raise NotImplementedError

    def alone(self) -> Scene:
        """The shapes on a sheet of their own, with 0,0 near its top left corner."""
        em, (right, low) = self.em, self.extent()
        paper = Rect("paper", -em, -1.5 * em, right + 2 * em, low + 2.5 * em)
        return Scene(paper.x, paper.y, paper.width, paper.height, (paper, *self.out), em)

    def wide_of(self, lists: list[tuple[str, list[Row]]]) -> float:
        """The width of the tables, and of the lines above and below them."""
        return max([34 * self.em, *(sum(self.column_widths(rows)) for _, rows in lists)])

    def extent(self) -> tuple[float, float]:
        """How far the shapes reach to the right and down."""
        ends: list[tuple[float, float]] = []
        for shape in self.out:
            if isinstance(shape, Line):
                ends += shape.points
            elif isinstance(shape, Rect):
                ends.append((shape.x + shape.width, shape.y + shape.height))
            elif isinstance(shape, Circle):
                ends.append((shape.x + shape.radius, shape.y + shape.radius))
            else:
                ends.append(text_box(shape)[2:])
        return max(x for x, _ in ends), max(y for _, y in ends)

    def banner(self, style: str, text: str, left: float, right: float, bottom: float) -> float:
        """A colored bar with a text across the top of the sheet. Return where the sheet starts."""
        em, size = self.em, 1.6 * self.em
        lines = wrap_bold(text, (right - left - em) / size)
        high = 2.6 * em + 1.3 * size * (len(lines) - 1)
        top, middle = bottom - high, (left + right) / 2
        self.out.append(Rect(style, left, top, right - left, high))
        for i, line in enumerate(lines):
            y = top + 1.3 * em + 1.3 * size * i
            self.out.append(Text("banner-text", middle, y, line, size))
        return top - em

    def title(self, text: str, x: float, y: float, wide: float) -> float:
        em, size = self.em, 1.7 * self.em
        for line in wrap_bold(text, wide / size):
            self.out.append(Text("head", x, y + 0.8 * em, line, size, "start"))
            y += 1.2 * size
        return y + 2.6 * em - 1.2 * size

    def view_title(self, text: str, y: float, wide: float) -> tuple[float, float]:
        """The name below a drawing that has no column. Return where it ends, and its last line."""
        size = BIG * self.em
        lines = wrap_bold(text, wide / size)
        for i, line in enumerate(lines):
            self.out.append(Text("head", 0, y + 1.2 * size * i, line, size, "start"))
        end = max(long(line, bold=True) for line in lines) * size
        return end, y + 1.2 * size * (len(lines) - 1)

    def lines(
        self, name: str, style: str, texts: list[str], x: float, y: float, wide: float
    ) -> float:
        size = MID * self.em
        self.out.append(Text(style, x, y, name, BIG * self.em, "start"))
        y += 1.6 * size
        for text in texts:
            self.out.append(Text("text", x, y, "-", size, "start"))
            for line in wrap(text, (wide - size) / size):
                self.out.append(Text("text", x + size, y, line, size, "start"))
                y += 1.3 * size
            y += 0.25 * size
        return y + 1.1 * size

    def table(self, name: str, rows: list[Row], x: float, y: float) -> float:
        """A table in a grid, with its name above it. The first row is the head. Return where what is
        below it starts.
        """
        em, columns = self.em, self.column_widths(rows)
        high, wide = 1.7 * em, sum(columns)
        self.out.append(Text("head", x, y, name, BIG * em, "start"))
        y += em
        for i, row in enumerate(rows):
            at, middle = x, y + (i + 0.5) * high
            self.out.append(Rect("grid", x, y + i * high, wide, high))
            for value, width in zip(row, columns, strict=True):
                if value == BRACKET:
                    self.crossed(at + PAD * em, middle - 0.4 * em, 1.8 * em, 0.8 * em)
                elif value != "":
                    text, size = (str(value), MID) if i else (str(value).upper(), SMALL)
                    self.out.append(Text("text", at + PAD * em, middle, text, size * em, "start"))
                at += width
        end = y + len(rows) * high
        for i in range(1, len(columns)):
            at = x + sum(columns[:i])
            self.out.append(Line("grid", ((at, y), (at, end))))
        return end + 2.2 * em

    def column_widths(self, rows: list[Row]) -> list[float]:
        head, *others = rows
        cells = [[long(str(v).upper()) * SMALL for v in head]]
        cells += [[1.8 if v == BRACKET else long(str(v)) * MID for v in row] for row in others]
        return [(max(column) + 2 * PAD) * self.em for column in zip(*cells, strict=True)]


def fitted(make: Callable[[float | None], P], asked: float | None) -> tuple[P, Scene]:
    """The sheet with the largest text up to `asked` mm that breaks nothing, and its drawing without
    the tables. Its text is never smaller than usual, unless `asked` is, and at most `MOST` times as
    large.

    A drawing is broken if texts clash on it, if one of them is smaller than usual, or if the notes
    have to say what the drawing says at the usual size.
    """
    usual = make(None)
    drawing = usual.draw(tables=False)
    if asked is None:
        return usual, drawing
    if asked <= usual.em:
        sheet = make(asked)
        return sheet, sheet.draw(tables=False)
    if clashes(drawing.shapes):
        return usual, drawing
    noted, sizes = set(usual.own_notes()), sizes_in(drawing.shapes)
    em = min(asked, MOST * usual.em)
    while em > usual.em:
        sheet = make(em)
        larger = sheet.draw(tables=False)
        now = sizes_in(larger.shapes)
        shrunk = any(now.get(word, size) < size - 0.01 for word, size in sizes.items())
        if not shrunk and set(sheet.own_notes()) <= noted and not clashes(larger.shapes):
            return sheet, larger
        em *= 0.95
    return usual, drawing


def sizes_in(shapes: Iterable[Shape]) -> dict[str, float]:
    """The size of each word, or the smallest one if a word is there more than once. A label can wrap
    in another way when it is larger, so its lines can't be compared.
    """
    out: dict[str, float] = {}
    for s in shapes:
        if isinstance(s, Text) and s.style != "behind-tag":
            for word in s.text.split():
                out[word] = min(s.size, out.get(word, s.size))
    return out


def clashes(shapes: Iterable[Shape]) -> list[tuple[str, str]]:
    """Each text that is on another text, or on a duct or a device that isn't its own, with what it is
    on. It reads what the files get, so it knows nothing of how a text found its place.

    `Text.over` names the kind of shape that a text belongs on. The text's own one is the shape of that
    kind under the middle of the text. Texts that belong on the paper need a space between them, or they read as one. The gray tags
    of what is behind a door are left out, because the door is drawn over them.
    """
    texts: list[Text] = []
    bodies: list[tuple[str, Box]] = []
    for s in shapes:
        if isinstance(s, Text) and s.style != "behind-tag":
            texts.append(s)
        elif isinstance(s, Rect) and s.style in ("duct", "device"):
            bodies.append((s.style, (s.x, s.y, s.x + s.width, s.y + s.height)))
        elif isinstance(s, Circle) and s.style == "device":
            r = s.radius
            bodies.append((s.style, (s.x - r, s.y - r, s.x + r, s.y + r)))
    found: list[tuple[str, str]] = []
    boxes: list[tuple[str, Box]] = []
    for text in texts:
        box = left, top, right, bottom = text_box(text)
        x, y = (left + right) / 2, (top + bottom) / 2
        for style, body in bodies:
            on = body[0] <= x <= body[2] and body[1] <= y <= body[3]
            if not (on and text.over == style) and overlap(box, body, TOUCH):
                found.append((text.text, style))
        space = SPACE * text.size / 2 if text.over == "paper" else 0.0
        if text.turned:
            box = left, top - space, right, bottom + space
        else:
            box = left - space, top, right + space, bottom
        boxes.append((text.text, box))
    return found + [(s, t) for (s, a), (t, b) in combinations(boxes, 2) if overlap(a, b)]


def overlap(a: Box, b: Box, by: float = 0.0) -> bool:
    """Whether two boxes share more than `by` mm in both directions."""
    return min(a[2], b[2]) - max(a[0], b[0]) > by and min(a[3], b[3]) - max(a[1], b[1]) > by


def long(text: str, bold: bool = False) -> float:
    """The width of a line, as a share of its size, with a little more for a font that isn't Arial."""
    return 1.05 * width_of(text, bold)


def stepped(most: float, em: float) -> float:
    """The largest of the three sizes that is no more than `most`, or `most` if that is smaller."""
    return next((size * em for size in (BIG, MID, SMALL) if size * em <= most), most)


def text_box(t: Text) -> Box:
    """The space that a text takes, about."""
    wide, high = long(t.text, STYLES[t.style].bold) * t.size, t.size
    before = {"start": 0.0, "middle": wide / 2, "end": wide}[t.anchor]
    if t.turned:
        return t.x - high / 2, t.y - wide + before, t.x + high / 2, t.y + before
    return t.x - before, t.y - high / 2, t.x - before + wide, t.y + high / 2


def spread(ordinates: Iterable[tuple[float, str]], step: float) -> list[tuple[float, float, str]]:
    """Give each ordinate a spot for its text, and keep the texts apart."""
    out: list[tuple[float, float, str]] = []
    for at, text in sorted(ordinates):
        spot = max(at, out[-1][1] + step) if out else at
        out.append((at, spot, text))
    return out


def wrap_bold(text: str, wide: float) -> list[str]:
    """Lines of bold letters that are no wider than `wide` letters of their size, by the widths of
    Helvetica or by the usual width, whichever is more. A word that is too long is cut.
    """

    def wide_of(line: str) -> float:
        return max(width_of(line, bold=True), LETTER * len(line))

    out = [""]
    for word in text.split():
        if out[-1] and wide_of(f"{out[-1]} {word}") > wide:
            out.append("")
        line = f"{out[-1]} {word}".strip()
        while wide_of(line) > wide and len(line) > 1:
            fits = max(
                1, next(n for n in range(len(line), 0, -1) if n == 1 or wide_of(line[:n]) <= wide)
            )
            out[-1], line = line[:fits], line[fits:]
            out.append("")
        out[-1] = line
    return out


def wrap(text: str, wide: float) -> list[str]:
    """Lines that are no wider than `wide` letters of their size, unless one word is."""
    out = [""]
    for word in text.split():
        if out[-1] and long(f"{out[-1]} {word}") > wide:
            out.append("")
        out[-1] = f"{out[-1]} {word}".strip()
    return out
