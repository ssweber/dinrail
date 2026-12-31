"""What every sheet has: arrows, tables, and lines of text. The sizes are shares of `em`."""

from __future__ import annotations

from collections.abc import Iterable

from ._helvetica import width as width_of
from ._lists import Row
from ._scene import NARROW, STYLES, Circle, Line, Rect, Scene, Shape, Text

LETTER = 0.56  # the usual width of a letter, as a share of its size
# The sizes of the texts, as shares of `em`. With `em` at 11 points, they are 11, 10 and 9.
BIG, MID, SMALL = 1.0, 10 / 11, 9 / 11
PAD = 0.5  # beside a text in a table, as a share of `em`
BRACKET = "[x]"  # stands for the sign of an end bracket in a table
CROWDED = 3.0  # how far a flat number may be from its line, as a share of `em`

Box = tuple[float, float, float, float]  # left, top, right, bottom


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
        name = f"{style}-arrow" if style in ("low", "wrong") else "arrow"
        self.out.append(Line(name, (sides[0], tip, sides[1])))

    def masked(self, *texts: Text, fill: str = "mask", inside: Box | None = None) -> None:
        """Texts on one plain rectangle, which hides the lines behind them. It stays off the outline of
        the box that it is `inside`.
        """
        boxes = [_letters(t, 0.1 * self.em) for t in texts]
        left, top = (min(box[i] for box in boxes) for i in (0, 1))
        right, low = (max(box[i] for box in boxes) for i in (2, 3))
        if inside:
            pen = 0.09 * self.em
            left, top = max(left, inside[0] + pen), max(top, inside[1] + pen)
            right, low = min(right, inside[2] - pen), min(low, inside[3] - pen)
        if left < right and top < low:
            self.out.append(Rect(fill, left, top, right - left, low - top))
        self.out += texts

    def ordered(self) -> list[Shape]:
        """The shapes with every text on top, and the holes to drill or cut right below them, so that no
        rectangle hides one. The tags of what is behind a door stay behind it.
        """

        def level(shape: Shape) -> int:
            if isinstance(shape, Text) and shape.style != "behind-tag":
                return 2
            return 1 if shape.style in ("hole", "cutout", "cutout-center") else 0

        return sorted(self.out, key=level)

    def flat_numbers(self, found: Iterable[tuple[float, str, str]], edge: float, way: int) -> float:
        """Numbers above (-1) or below (1) an edge, each with its place along it and with the words
        for a line of their own. Return how far they reach, or 0 if they are too crowded to lie flat.
        """
        em = self.em
        spots: list[tuple[float, float, str, str]] = []
        end = float("-inf")
        for at, number, what in sorted(found):
            half = max(long(number) * MID, long(what) * SMALL) * em / 2 + 0.25 * em
            spot = max(at, end + half)
            if spot - at > CROWDED * em:
                return 0.0
            spots.append((at, spot, number, what))
            end = spot + half
        jog, rows = 1.6 * em, 1 + any(what for *_, what in spots)
        for at, spot, number, what in spots:
            points = ((at, edge), (at, edge + way * jog / 2), (spot, edge + way * jog))
            self.out.append(Line("dim", points))
            lines = [("size", number, MID), *([("detail", what, SMALL)] if what else [])]
            for i, (style, text, size) in enumerate(lines if way > 0 else reversed(lines)):
                y = edge + way * (jog + (0.65 + 0.95 * i) * em)
                self.out.append(Text(style, spot, y, text, size * em))
        return jog + (0.3 + 0.95 * rows) * em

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


def overlap(a: Box, b: Box, by: float = 0.0) -> bool:
    """Whether two boxes share more than `by` mm in both directions."""
    return min(a[2], b[2]) - max(a[0], b[0]) > by and min(a[3], b[3]) - max(a[1], b[1]) > by


def long(text: str, bold: bool = False, narrow: bool = False) -> float:
    """The width of a line, as a share of its size, with a little more for a font that isn't Arial."""
    return 1.05 * width_of(text, bold) * (NARROW if narrow else 1)


def stepped(most: float, em: float) -> float:
    """The largest of the three sizes that is no more than `most`, or `most` if that is smaller."""
    return next((size * em for size in (BIG, MID, SMALL) if size * em <= most), most)


def text_box(t: Text) -> Box:
    """The space that a text takes, about."""
    style = STYLES[t.style]
    wide, high = long(t.text, style.bold, style.narrow) * t.size, t.size
    before = {"start": 0.0, "middle": wide / 2, "end": wide}[t.anchor]
    if t.turned:
        return t.x - high / 2, t.y - wide + before, t.x + high / 2, t.y + before
    return t.x - before, t.y - high / 2, t.x - before + wide, t.y + high / 2


def _letters(t: Text, room: float) -> Box:
    """The letters of a text alone, with a little room around them."""
    left, top, right, low = text_box(t)
    slack = 0.13 * t.size - room  # a capital letter is about 3/4 of the size
    if t.turned:
        return left + slack, top - room, right - slack, low + room
    return left - room, top + slack, right + room, low - slack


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
