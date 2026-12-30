"""What every sheet has: arrows, tables, and lines of text. The sizes are shares of `em`."""

from __future__ import annotations

from collections.abc import Iterable

from ._lists import Row
from ._scene import Line, Rect, Shape, Text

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


def wrap(text: str, letters: float) -> list[str]:
    out = [""]
    for word in text.split():
        if out[-1] and len(out[-1]) + 1 + len(word) > letters:
            out.append("")
        out[-1] = f"{out[-1]} {word}".strip()
    return out
