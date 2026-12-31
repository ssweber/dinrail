"""What every sheet has: arrows, tables, and lines of text. The sizes are shares of `em`."""

from __future__ import annotations

from collections.abc import Iterable

from ._helvetica import width as width_of
from ._lists import Row
from ._scene import Circle, Line, Rect, Shape, Text

LETTER = 0.56  # the usual width of a letter, as a share of its size
CAPITAL = 0.68  # of a tag or a part number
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
        """A line with an arrow at both ends."""
        self.out.append(Line(style, (a, b)))
        n = 0.45 * self.em
        length = max(abs(b[0] - a[0]), abs(b[1] - a[1])) or 1.0
        x, y = (b[0] - a[0]) / length * n, (b[1] - a[1]) / length * n
        for (px, py), way in ((a, 1), (b, -1)):
            tips = [(px + way * (x + s * y / 2), py + way * (y + s * x / 2)) for s in (-1, 1)]
            self.out.append(Line(style, (tips[0], (px, py), tips[1])))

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

    def lines(
        self, name: str, style: str, texts: list[str], x: float, y: float, wide: float, size: float
    ) -> float:
        self.out.append(Text(style, x, y, name, 1.15 * size, "start"))
        y += 1.6 * size
        for text in texts:
            self.out.append(Text("text", x, y, "-", size, "start"))
            for line in wrap(text, (wide - size) / (0.52 * size)):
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


def text_box(t: Text) -> tuple[float, float, float, float]:
    """The space that a text takes, about."""
    long, high = LETTER * len(t.text) * t.size, t.size
    before = {"start": 0.0, "middle": long / 2, "end": long}[t.anchor]
    if t.turned:
        return t.x - high / 2, t.y - long + before, t.x + high / 2, t.y + before
    return t.x - before, t.y - high / 2, t.x - before + long, t.y + high / 2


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

    def long(line: str) -> float:
        return max(width_of(line.encode("cp1252", "replace"), bold=True), LETTER * len(line))

    out = [""]
    for word in text.split():
        if out[-1] and long(f"{out[-1]} {word}") > wide:
            out.append("")
        line = f"{out[-1]} {word}".strip()
        while long(line) > wide and len(line) > 1:
            fits = max(
                1, next(n for n in range(len(line), 0, -1) if n == 1 or long(line[:n]) <= wide)
            )
            out[-1], line = line[:fits], line[fits:]
            out.append("")
        out[-1] = line
    return out


def wrap(text: str, letters: float) -> list[str]:
    out = [""]
    for word in text.split():
        if out[-1] and len(out[-1]) + 1 + len(word) > letters:
            out.append("")
        out[-1] = f"{out[-1]} {word}".strip()
    return out
