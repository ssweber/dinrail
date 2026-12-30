"""Draw a layout as a sheet of plain shapes, full size.

The panel is at the left. Its dimensions are ordinates from the top left corner to the centers of the
rails and ducts, and gaps between the devices. The column at the right says what the panel is, what
is wrong with it, and what to buy, cut and drill. Nobody builds from a layout that doesn't fit, so
that one has no dimensions.

Every text is a share of `Sheet.em`, which grows with the panel, because the sheet is printed to fit
the paper.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field

from ._check import bare
from ._layout import NEAR, Clearance, Finding, Item, Layout, Placed
from ._lists import Row, cut_of, cut_span, cuts, holes_of, number, parts
from ._parts import PanelPart
from ._scene import Circle, Line, Mark, Rect, Scene, Shape, Text
from ._tree import SPACINGS, UNITS, Device, Duct, Rail, _spacing

LETTER = 0.56  # the usual width of a letter, as a share of its size
CAPITAL = 0.68  # of a tag or a part number


def scene_of(layout: Layout) -> Scene:
    return _Sheet(layout).draw()


@dataclass
class _Sheet:
    layout: Layout
    out: list[Shape] = field(default_factory=list)

    def __post_init__(self) -> None:
        panel, placed = self.layout.panel, self.layout.placed
        self.em = max(6.0, max(panel.width, panel.height) / 62)
        self.right = max([panel.width, *(p.x + p.width for p in placed)])
        self.bottom = max([panel.height, *(p.y + p.height for p in placed)])
        self.fits = not any(self.layout.over)
        self.marks: dict[Item, Mark] = {}
        for level in ("warning", "error"):
            for f in self.findings(level):
                about = (*f.items, *(c.device for c in f.clearances))
                self.marks.update(dict.fromkeys(about, level))

    def findings(self, level: str) -> list[Finding]:
        return [f for f in self.layout.findings if f.level == level]

    def size(self, mm: float) -> str:
        return number(self.layout, mm)

    def draw(self) -> Scene:
        em = self.em
        self.panel()
        reach = 2 * em
        if self.fits:
            reach = self.ordinates() + em
            self.gaps()
        self.low_clearances()
        self.overall()
        left = -reach
        column = self.right + 6 * em
        wide, low = self.column(column)
        top = -reach
        if any(f.level != "info" for f in self.layout.findings):
            top -= 3.6 * em
            self.banner(left, column + wide, top + em)
        low = max(low, self.bottom + 8 * em)
        width, height = column + wide + em - left + em, low - top + em
        paper = Rect("paper", left - em, top, width, height)
        return Scene(left - em, top, width, height, (paper, *self.out))

    # ---- The panel ----

    def panel(self) -> None:
        panel, placed, m = self.layout.panel, self.layout.placed, self.layout.panel.margin
        if m:
            inside = (panel.width - 2 * m, panel.height - 2 * m)
            self.out.append(Rect("margin", m, m, *inside))
        for kind in (Duct, Rail):
            for p in placed:
                if isinstance(p.item, kind):
                    self.material(p)
        for p in placed:
            if isinstance(p.item, Duct):
                self.duct_text(p, p.item)
        for p in placed:
            if isinstance(p.item, Device):
                self.device(p, p.item)
        for x, y in panel.bolts:
            self.out.append(Circle("bolt", x, y, panel.hole / 2))
        if not self.fits:
            self.outside()
        self.out.append(Rect("panel", 0, 0, panel.width, panel.height))

    def material(self, p: Placed) -> None:
        """A rail or a duct, at the length that it is cut to, with its centerline."""
        start, cut = cut_span(self.layout, p) if self.fits else (p.y, p.height)
        if not self.fits:
            start, cut = (p.y, p.height) if p.vertical else (p.x, p.width)
        body = (p.x, start, p.width, cut) if p.vertical else (start, p.y, cut, p.height)
        kind = "duct" if isinstance(p.item, Duct) else "rail"
        self.out.append(Rect(kind, *body, mark=self.marks.get(p.item, "")))
        if p.vertical:
            middle = p.x + p.width / 2
            ends = ((middle, start), (middle, start + cut))
        else:
            middle = p.y + p.height / 2
            ends = ((start, middle), (start + cut, middle))
        self.out.append(Line("center", ends))

    def duct_text(self, p: Placed, duct: Duct) -> None:
        text = f"{duct.size} duct"
        if self.fits:
            text += f", cut {self.size(cut_of(self.layout, p))}"
            if p.shortened:
                text += f", starts at {self.size(p.y if p.vertical else p.x)}"
        room = p.height if p.vertical else p.width
        size = min(0.9 * self.em, 0.7 * duct.width, 0.9 * room / (LETTER * len(text)))
        x, y = p.x + p.width / 2, p.y + p.height / 2
        self.out.append(Text("detail", x, y, text, size, turned=p.vertical, halo=True))

    def device(self, p: Placed, device: Device) -> None:
        self.out.append(
            Rect("device", p.x, p.y, p.width, p.height, mark=self.marks.get(device, ""))
        )
        if device.bracket:
            low, high = (p.x, p.y), (p.x + p.width, p.y + p.height)
            self.out.append(Line("unit", (low, high)))
            self.out.append(Line("unit", ((low[0], high[1]), (high[0], low[1]))))
        each = device.part.width if device.part else (p.height if p.vertical else p.width)
        for i in range(1, device.count):
            if p.vertical:
                ends = ((p.x, p.y + i * each), (p.x + p.width, p.y + i * each))
            else:
                ends = ((p.x + i * each, p.y), (p.x + i * each, p.y + p.height))
            self.out.append(Line("unit", ends))
        for x, y in holes_of(p):
            self.out.append(Line("hole", ((x - 4, y), (x + 4, y))))
            self.out.append(Line("hole", ((x, y - 4), (x, y + 4))))
        if device.tag:
            self.tag(p, device.tag + (f" ({device.count})" if device.count > 1 else ""))

    def tag(self, p: Placed, text: str) -> None:
        """The tag, turned if the device is narrow, or above it if it is too narrow for that."""
        em = self.em
        letters = CAPITAL * len(text)
        x, y = p.x + p.width / 2, p.y + p.height / 2
        flat = min(1.1 * em, 0.92 * p.width / letters, 0.8 * p.height)
        turned = min(1.1 * em, 0.92 * p.height / letters, 0.8 * p.width)
        if max(flat, turned) < 0.6 * em and not p.vertical:
            top = p.y - 1.1 * em
            wide = CAPITAL * (len(text) + 1) * 0.9 * em
            crowded = any(
                q is not p and q.line is None and abs(q.x + q.width / 2 - x) < wide and q.width < em
                for q in self.layout.placed
                if q.y < p.y + p.height and p.y < q.y + q.height
            )
            if crowded:  # slim devices side by side: turned, so that each has its own width
                size = min(0.9 * em, 0.95 * p.width)
                self.out.append(Text("tag", x, p.y - 0.4 * em, text, size, "start", turned=True))
            else:
                self.out.append(Line("unit", ((x, p.y), (x, top + 0.5 * em))))
                self.out.append(Text("tag", x, top, text, 0.9 * em, halo=True))
        else:
            turn = turned > 1.3 * flat
            size = max(flat, turned) if turn else flat
            self.out.append(Text("tag", x, y, text, size, turned=turn, halo=True))

    def outside(self) -> None:
        """Tint what is past the edge of the panel."""
        panel = self.layout.panel
        for p in self.layout.placed:
            right, bottom = p.x + p.width, p.y + p.height
            if right > panel.width + NEAR:
                x = max(p.x, panel.width)
                self.out.append(Rect("outside", x, p.y, right - x, p.height))
            if bottom > panel.height + NEAR and p.x < panel.width:
                y = max(p.y, panel.height)
                wide = min(right, panel.width) - p.x
                self.out.append(Rect("outside", p.x, y, wide, bottom - y))

    # ---- Dimensions ----

    def ordinates(self) -> float:
        """From the top left corner to the center of each rail and duct. Return how far they reach."""
        em = self.em
        down: dict[tuple[float, str], None] = {}
        across: dict[tuple[float, str], None] = {}
        for p in self.layout.placed:
            if isinstance(p.item, Device):
                continue
            middle = p.x + p.width / 2 if p.vertical else p.y + p.height / 2
            what = "center of duct"
            if isinstance(p.item, Rail):
                middle = middle if p.line is None else p.line
                what = f"center of rail, cut {self.size(cut_of(self.layout, p))}"
            (across if p.vertical else down)[middle, what] = None
        jog = 1.6 * em
        for at, spot, what in _spread(down, 2.1 * em):
            self.out.append(Line("dim", ((0, at), (-jog / 2, at), (-jog, spot))))
            x = -jog - 0.3 * em
            self.out.append(Text("size", x, spot - 0.45 * em, self.size(at), em, "end"))
            self.out.append(Text("detail", x, spot + 0.5 * em, what, 0.65 * em, "end"))
        for at, spot, what in _spread(across, 2.1 * em):
            self.out.append(Line("dim", ((at, 0), (at, -jog / 2), (spot, -jog))))
            y = -jog - 0.3 * em
            size, detail = (spot - 0.45 * em, y), (spot + 0.5 * em, y)
            self.out.append(Text("size", *size, self.size(at), em, "start", turned=True))
            self.out.append(Text("detail", *detail, what, 0.65 * em, "start", turned=True))
        longest = max((len(what) for _, what in (*down, *across)), default=0)
        return jog + 0.3 * em + max(4 * em, LETTER * longest * 0.65 * em)

    def gaps(self) -> None:
        """The gaps between the devices of a rail. The others touch."""
        spots = {p.item: p for p in self.layout.placed}
        for rail, placed in spots.items():
            if not isinstance(rail, Rail):
                continue
            devices = [spots[d] for d in rail.devices]
            line = placed.line or 0.0
            end = placed.y if placed.vertical else placed.x
            high = [0.0]
            for p in devices:
                start, size = (p.y, p.height) if p.vertical else (p.x, p.width)
                reach = p.x + p.width - line if p.vertical else line - p.y
                if start - end > NEAR:
                    self.gap(line, end, start, min(high[-1], reach) or reach, placed.vertical)
                end = start + size
                high.append(reach)

    def gap(self, line: float, a: float, b: float, reach: float, vertical: bool) -> None:
        em, text = self.em, self.size(b - a)
        room = LETTER * len(text) * em + 1.4 * em

        def at(along: float, across: float) -> tuple[float, float]:
            """`across` is up from the line, or to the right of a vertical one."""
            return (line + across, along) if vertical else (along, line - across)

        if b - a > (1.6 * em if vertical else room):
            self.span("dim", at(a, 0), at(b, 0))
            self.out.append(Text("size", *at((a + b) / 2, 0), text, 0.9 * em, halo=True))
            return
        # Too narrow for its text, which goes past the lower of the two devices.
        out = reach + 0.8 * em
        self.out.append(Line("dim", (at((a + b) / 2, 0), at((a + b) / 2, out - 0.4 * em))))
        anchor = "start" if vertical else "end"
        self.out.append(Text("size", *at(b, out), text, 0.8 * em, anchor, halo=True))

    def span(self, style: str, a: tuple[float, float], b: tuple[float, float]) -> None:
        """A line with an arrow at both ends."""
        self.out.append(Line(style, (a, b)))
        n = 0.45 * self.em
        length = max(abs(b[0] - a[0]), abs(b[1] - a[1])) or 1.0
        x, y = (b[0] - a[0]) / length * n, (b[1] - a[1]) / length * n
        for (px, py), way in ((a, 1), (b, -1)):
            tips = [(px + way * (x + s * y / 2), py + way * (y + s * x / 2)) for s in (-1, 1)]
            self.out.append(Line(style, (tips[0], (px, py), tips[1])))

    def low_clearances(self) -> None:
        """Where a device has less free space than it should, with both numbers."""
        spots = {p.item: p for p in self.layout.placed}
        found = [c for f in self.layout.findings if f.level != "info" for c in f.clearances]
        for c in found:
            p = spots[c.device]
            free = max(0.0, c.free)
            x, y = p.x + p.width / 2, p.y + p.height / 2
            ends = {
                "above": ((x, p.y - free), (x, p.y)),
                "below": ((x, p.y + p.height), (x, p.y + p.height + free)),
                "to the left of": ((p.x - free, y), (p.x, y)),
                "to the right of": ((p.x + p.width, y), (p.x + p.width + free, y)),
            }[c.where]
            self.span("low", *ends)
            x, y = (ends[0][0] + ends[1][0]) / 2, (ends[0][1] + ends[1][1]) / 2
            across = p.width if x == p.x + p.width / 2 else free
            panel = self.layout.panel  # as the finding prints them
            text = (bare(panel, free), f"of {bare(panel, self.should(c))}")
            size = min(0.8 * self.em, across / (LETTER * max(len(t) for t in text)))
            for line, move in zip(text, (-0.55, 0.55), strict=True):
                self.out.append(Text("low-size", x, y + move * size, line, size, halo=True))

    def should(self, c: Clearance) -> float:
        if c.free < c.need - NEAR:
            return c.need
        return c.asked if c.free < c.asked - NEAR else c.maker

    def overall(self) -> None:
        """The size of the panel and its margin, and a bar to check the scale of a print."""
        panel, em = self.layout.panel, self.em
        y, x = self.bottom + 2.4 * em, self.right + 2.4 * em
        for a, b in (((0, y), (panel.width, y)), ((x, 0), (x, panel.height))):
            self.span("dim", a, b)
        for at in (0, panel.width):
            self.out.append(Line("dim", ((at, self.bottom + 0.5 * em), (at, y + 0.5 * em))))
        for at in (0, panel.height):
            self.out.append(Line("dim", ((self.right + 0.5 * em, at), (x + 0.5 * em, at))))
        wide, high = f"{self.size(panel.width)} wide", f"{self.size(panel.height)} high"
        self.out.append(Text("size", panel.width / 2, y, wide, em, halo=True))
        self.out.append(Text("size", x, panel.height / 2, high, em, turned=True, halo=True))
        inches = panel.units == "in"
        bar = 10 * UNITS["in"] if inches else 200.0
        top = self.bottom + 5 * em
        for i in range(5):
            style = "bar" if i % 2 == 0 else "bolt"
            self.out.append(Rect(style, i * bar / 5, top, bar / 5, 0.5 * em))
        text = f"{'10 in' if inches else '200 mm'} long. On a print, measure it to get the scale."
        self.out.append(Text("detail", bar + 0.8 * em, top + 0.25 * em, text, 0.75 * em, "start"))

    # ---- The column ----

    def banner(self, left: float, right: float, top: float) -> None:
        errors, warnings = self.findings("error"), self.findings("warning")
        style, count = "error-banner", len(errors)
        if not self.fits:
            panel, (wider, higher) = self.layout.panel, self.layout.over
            needs = f"{self.size(panel.width + wider)} x {self.size(panel.height + higher)}"
            has = f"{self.size(panel.width)} x {self.size(panel.height)}"
            text = f"DOES NOT FIT. DO NOT BUILD. It needs {needs} {panel.units}, and has {has}."
        elif errors:
            text = f"DO NOT BUILD. {count} error{'s' * (count > 1)}, listed at the right."
        else:
            style, count = "warning-banner", len(warnings)
            text = f"CHECK FIRST. {count} warning{'s' * (count > 1)}, listed at the right."
        em = self.em
        self.out.append(Rect(style, left, top, right - left, 2.6 * em))
        self.out.append(Text("banner-text", (left + right) / 2, top + 1.3 * em, text, 1.6 * em))

    def column(self, x: float) -> tuple[float, float]:
        """The title block, the findings, the lists and the notes. Return its width and its end."""
        panel, em = self.layout.panel, self.em
        small = 0.78 * em
        lists: list[tuple[str, list[Row]]] = [("Parts", self.part_rows())]
        if self.fits:
            lists.append(("Cut list", self.cut_rows()))
            if len(drilled := self.hole_rows()) > 1:
                lists.append(("Holes", drilled))
        tables = [(name, rows, _columns(rows, small)) for name, rows in lists]
        wide = max(34 * em, *(sum(columns) for _, _, columns in tables))
        y = 0.0
        self.out.append(
            Text("head", x, y + 0.8 * em, panel.title or "Back panel", 1.7 * em, "start")
        )
        y += 2.6 * em
        size = f"{self.size(panel.width)} x {self.size(panel.height)} {panel.units}"
        about = [("Panel", f"{panel.name}, {size}" if panel.name else size)]
        about += [("Spacing", self.spacing()), *((k, v) for k, v in panel.stated.items() if v)]
        for name, value in about:
            self.out.append(Text("head", x, y, name, small, "start"))
            self.out.append(Text("text", x + 6 * em, y, value, small, "start"))
            y += 1.4 * small
        y += 0.6 * em
        for level, name in (("error", "Errors"), ("warning", "Warnings")):
            if found := [f.text for f in self.findings(level)]:
                style = "error-text" if level == "error" else "low-size"
                y = self.lines(name, style, found, x, y, wide, small)
        for name, rows, columns in tables:
            y = self.table(name, rows, columns, x, y, wide, small)
        return wide, self.lines("Notes", "head", self.notes(), x, y, wide, small)

    def spacing(self) -> str:
        panel = self.layout.panel
        for name in SPACINGS[panel.units]:
            if panel.spacing == _spacing(name, panel.units):
                return name
        return "the shop's own"

    def part_rows(self) -> list[Row]:
        rows = [(tags, count, name, what) for name, count, what, tags in parts(self.layout)[1:]]
        return [("Tag", "Qty", "Part", ""), *rows]

    def cut_rows(self) -> list[Row]:
        longest = [r for r in cuts(self.layout)[1:]]
        unit = UNITS[self.layout.panel.units]
        rows: list[Row] = []
        for item, kind, length, _, count in longest:
            name = f"{kind} mm rail" if item == "rail" else f"{kind} {self.layout.panel.units} duct"
            rows.append((count, self.size(float(length) * unit), name))
        return [("Qty", "Length", ""), *rows]

    def hole_rows(self) -> list[Row]:
        rows: list[Row] = [("Tag", "From left", "From top", "Slot, wide x high")]
        for p in self.layout.placed:
            holes = holes_of(p)
            if holes and isinstance(p.item, Device) and isinstance(p.item.part, PanelPart):
                left, top = (sorted({round(h[a], 6) for h in holes}) for a in (0, 1))
                slot = p.item.part.slot
                rows.append(
                    (
                        p.item.tag,
                        " and ".join(self.size(v) for v in left),
                        " and ".join(self.size(v) for v in top),
                        f"{slot[0]:g} x {slot[1]:g} mm",
                    )
                )
        return rows

    def notes(self) -> list[str]:
        panel = self.layout.panel
        unit = "inches" if panel.units == "in" else "mm"
        out: list[str] = []
        if self.fits:
            text = (
                f"Sizes are in {unit}, from the top left corner of the panel to the centers of the "
            )
            out.append(text + "rails and ducts.")
            if panel.margin:
                start = f"start {self.size(panel.margin)} from the edge, at the dashed line"
                out.append(f"Rails and ducts {start}, or end against what they meet.")
            spans = [(p, cut_span(self.layout, p)[1]) for p in self.layout.placed]
            rails = [(p, n) for p, n in spans if not isinstance(p.item, Device)]
            if any(n < (p.height if p.vertical else p.width) - NEAR for p, n in rails):
                out.append(
                    f"What fits between two things is cut {self.size(panel.cut_short)} short or a "
                    "little more, so that it drops in. Center it in its opening."
                )
            out.append("Devices on a rail touch each other, unless a gap is given.")
        if any(isinstance(p.item, Device) and p.item.bracket for p in self.layout.placed):
            out.append("A box with a cross is an end bracket.")
        if self.findings("warning"):
            out.append("Orange shows the free space that there is, of what there should be.")
        if not panel.bolts:
            out.append("The bolt holes of this panel aren't known. Check that nothing covers them.")
        return out

    def lines(
        self, name: str, style: str, texts: list[str], x: float, y: float, wide: float, size: float
    ) -> float:
        self.out.append(Text(style, x, y, name, 1.15 * size, "start"))
        y += 1.6 * size
        for text in texts:
            self.out.append(Text("text", x, y, "-", size, "start"))
            for line in _wrap(text, (wide - size) / (0.52 * size)):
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
                self.out.append(Text("text" if i else "detail", at, y, str(value), size, "start"))
                at += width
            y += 0.75 * size
            if i == 0:
                self.out.append(Line("rule", ((x, y), (x + wide, y))))
            y += 0.75 * size
        return y + 1.2 * size


def _spread(ordinates: Iterable[tuple[float, str]], step: float) -> list[tuple[float, float, str]]:
    """Give each ordinate a spot for its text, and keep the texts apart."""
    out: list[tuple[float, float, str]] = []
    for at, text in sorted(ordinates):
        spot = max(at, out[-1][1] + step) if out else at
        out.append((at, spot, text))
    return out


def _columns(rows: list[Row], size: float) -> list[float]:
    longest = [max(len(str(v)) for v in column) for column in zip(*rows, strict=True)]
    return [(n * 0.62 + 1.4) * size for n in longest]


def _wrap(text: str, letters: float) -> list[str]:
    out = [""]
    for word in text.split():
        if out[-1] and len(out[-1]) + 1 + len(word) > letters:
            out.append("")
        out[-1] = f"{out[-1]} {word}".strip()
    return out
