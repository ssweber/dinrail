"""What every sheet has: arrows, tables, and lines of text. The sizes are shares of `em`."""

from __future__ import annotations

from collections.abc import Iterable

from ._helvetica import width as width_of
from ._lists import Row
from ._scene import STYLES, Circle, Line, Rect, Shape, Text

LETTER = 0.56  # the usual width of a letter, as a share of its size
# The sizes of the texts, as shares of `em`. With a tag at ferrule's 8 points, they are its 8, 7 and 6.
BIG, MID, SMALL = 1.0, 0.875, 0.75
BRACKET = "[x]"  # stands for the sign of an end bracket in a table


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
        self, name: str, style: str, texts: list[str], x: float, y: float, wide: float, size: float
    ) -> float:
        self.out.append(Text(style, x, y, name, 1.15 * size, "start"))
        y += 1.6 * size
        for text in texts:
            self.out.append(Text("text", x, y, "-", size, "start"))
            for line in wrap(text, (wide - size) / size):
                self.out.append(Text("text", x + size, y, line, size, "start"))
                y += 1.3 * size
            y += 0.25 * size
        return y + 1.1 * size

    def table(
        self,
        name: str,
        rows: list[Row],
        columns: list[float],
        x: float,
        y: float,
        wide: float,
        size: float,
    ) -> float:
        self.out.append(Text("head", x, y, name, 1.15 * size, "start"))
        y += 1.7 * size
        for i, row in enumerate(rows):
            at = x
            for value, width in zip(row, columns, strict=True):
                if value == BRACKET:
                    box = (at, y - 0.45 * size, 2 * size, 0.9 * size)
                    self.crossed(*box)
                elif value != "":
                    style = "text" if i else "detail"
                    self.out.append(Text(style, at, y, str(value), size, "start"))
                at += width
            y += 0.75 * size
            if i == 0:
                self.out.append(Line("rule", ((x, y), (x + wide, y))))
            y += 0.75 * size
        return y + 1.2 * size


def long(text: str, bold: bool = False) -> float:
    """The width of a line, as a share of its size, with a little more for a font that isn't Arial."""
    return 1.05 * width_of(text, bold)


def stepped(most: float, em: float) -> float:
    """The largest of the three sizes that is no more than `most`, or `most` if that is smaller."""
    return next((size * em for size in (BIG, MID, SMALL) if size * em <= most), most)


def text_box(t: Text) -> tuple[float, float, float, float]:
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


def column_widths(rows: list[Row], size: float) -> list[float]:
    longest = [max(len(str(v)) for v in column) for column in zip(*rows, strict=True)]
    return [(n * 0.62 + 1.4) * size for n in longest]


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
