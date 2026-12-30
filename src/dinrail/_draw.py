"""Draw a layout as a sheet of plain shapes, full size.

The panel is at the left. Its dimensions are ordinates from the top left corner to the centers of the
rails and ducts, and gaps between the devices. An ordinate stands on the side of the panel from which
nothing hides what it is for: with two columns of rails, those of the left one are at the left, and
those of the right one at the right. What is in the middle has its number at its own end. The column at the right says what the panel is, what
is wrong with it, and what to buy, cut and drill. Nobody builds from a layout that doesn't fit, so
that one has no dimensions.

Every text is a share of `Sheet.em`, which grows with the panel, because the sheet is printed to fit
the paper.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from typing import Literal

from ._check import bare, show
from ._gaps import needs_of
from ._layout import NEAR, Clearance, Finding, Item, Layout, Placed, Side
from ._lists import Row, cut_of, cut_span, holes_of, number, parts
from ._looks import LOOKS, moved, turned
from ._parts import ScrewedDown
from ._scene import Circle, Line, Mark, Rect, Scene, Shape, Text
from ._sizes import larger
from ._tree import BOLT_ROOM, RAIL_WIDTH, SPACINGS, UNITS, Device, Duct, Rail, X, Y, _spacing

LETTER = 0.56  # the usual width of a letter, as a share of its size
CAPITAL = 0.68  # of a tag or a part number
LESS = "Less space than recommended"
BRACKET = "[x]"  # stands for the sign of an end bracket in a table
End = Literal["start", "end", "middle"]


def scene_of(layout: Layout) -> Scene:
    return _Sheet(layout).draw()


def sizes_of(layout: Layout) -> Scene:
    """The layout beside the same one on the next two common sizes, all to one scale."""
    panel, unit = layout.panel, UNITS[layout.panel.units]
    found = [(None, layout), *larger(panel)]
    em = max(max(one.panel.width, one.panel.height) for _, one in found) / 36
    base = max(one.panel.height + one.over[Y] for _, one in found) + 2 * em
    shapes: list[Shape] = []
    x = 0.0
    for size, one in found:
        sheet = _Sheet(one)
        sheet.em = 0.8 * em
        sheet.panel(plain=True)
        shapes += [_shifted(shape, x, base - 2 * em - one.panel.height) for shape in sheet.out]
        gaps = [c.free for c in one.clearances if c.asked < c.full - NEAR]
        lines = ["Your panel"]
        if size:
            high, wide = (f"{mm / unit:g}" for mm in (size.box_height, size.box_width))
            lines = [f"Enclosure {high} high, {wide} wide"]
        lines.append(
            f"Panel {sheet.size(one.panel.height)} high, {sheet.size(one.panel.width)} wide"
        )
        if any(one.over):
            lines.append("Does not fit")
        elif one.shrunk:
            lines.append(f"Gaps down to {sheet.size(min(gaps))} {panel.units}")
        elif panel.spacing.makers:
            lines.append("Recommended gaps")
        for i, text in enumerate(lines):
            style = "text" if i else "head"
            shapes.append(Text(style, x, base + 1.5 * i * em, text, em, "start"))
        words = max(LETTER * len(text) * em for text in lines)
        x += max(one.panel.width + one.over[X], words) + 3 * em
    top = min(base - 2 * em - one.panel.height for _, one in found) - 2 * em
    if panel.title:
        shapes.append(Text("head", 0, top, panel.title, 1.5 * em, "start"))
    left, top = -2 * em, top - 2 * em
    wide, high = x - left, base + 4.5 * em - top
    return Scene(left, top, wide, high, (Rect("paper", left, top, wide, high), *shapes))


def _shifted(shape: Shape, x: float, y: float) -> Shape:
    if isinstance(shape, Line):
        return replace(shape, points=tuple((x + u, y + v) for u, v in shape.points))
    return replace(shape, x=x + shape.x, y=y + shape.y)


@dataclass
class _Sheet:
    layout: Layout
    out: list[Shape] = field(default_factory=list)
    unplaced: list[Device] = field(default_factory=list)  # with a label that has no room
    kept: list[str] = field(default_factory=list)  # why a space is free, if that has no room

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
        reach = dict.fromkeys(((v, e) for v in (False, True) for e in ("start", "end")), 0.0)
        if self.fits:
            for vertical, end in reach:
                reach[vertical, end] = self.ordinates(vertical, end)
            self.inside_ordinates()
            self.gaps()
            self.rail_lengths()
        self.low_clearances()
        self.labels()
        self.right += reach[False, "end"]
        self.bottom += reach[True, "end"]
        self.overall()
        left, top = -reach[False, "start"] - 2 * em, -reach[True, "start"] - 2 * em
        column = self.right + 6 * em
        wide, low = self.column(column)
        if any(f.level != "info" for f in self.layout.findings):
            top -= 3.6 * em
            self.banner(left, column + wide, top + em)
        low = max(low, self.bottom + 8 * em)
        width, height = column + wide + em - left + em, low - top + em
        paper = Rect("paper", left - em, top, width, height)
        return Scene(left - em, top, width, height, (paper, *self.out))

    # ---- The panel ----

    def panel(self, plain: bool = False) -> None:
        """The panel and what is on it. A `plain` one has nothing to build from."""
        panel, placed, m = self.layout.panel, self.layout.placed, self.layout.panel.margin
        if m:
            inside = (panel.width - 2 * m, panel.height - 2 * m)
            self.out.append(Rect("margin", m, m, *inside))
        for kind in (Duct, Rail):
            for p in placed:
                if isinstance(p.item, kind):
                    self.material(p)
        if self.fits and not plain:
            self.leaders()
        for p in placed:
            if isinstance(p.item, Device):
                self.keep_free(p, p.item)
        for p in placed:
            if isinstance(p.item, Device):
                self.device(p, p.item)
        if not self.fits:
            self.outside()
        for p in placed:
            if isinstance(p.item, Duct) and not plain:
                self.duct_text(p, p.item)
        for p in placed:  # after all of them, so that none covers the tag of its neighbor
            if isinstance(p.item, Device) and p.item.tag:
                self.name(p, p.item)
                if _lined(p):  # over the white around its letters
                    mark = self.marks.get(p.item, "")
                    self.out.append(Rect("outline", p.x, p.y, p.width, p.height, mark=mark))
        for x, y in panel.bolts:
            # Without the size of the hole, the space that is kept free for it.
            style, radius = ("bolt", panel.hole / 2) if panel.hole else ("keep", BOLT_ROOM)
            self.out.append(Circle(style, x, y, radius))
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
        gap = 0.7 * self.em  # to a number beside it
        spot, free = self.clear_spot(p, room, LETTER * len(text) * size / 2 + gap)
        size = min(size, max(0.55 * self.em, 2 * (free - gap) / (LETTER * len(text))))
        if p.vertical:
            y = p.y + spot
        else:
            x = p.x + spot
        self.out.append(Text("detail", x, y, text, size, turned=p.vertical, halo=True, over="duct"))

    def clear_spot(self, p: Placed, room: float, half: float) -> tuple[float, float]:
        """The spot along a duct that is nearest to its middle and that no number or leader takes.
        If there is none, the one that is farthest from them. Return how much is free around it too.
        """
        start = _span(p)[0]
        taken = [
            _middle(q) - start for q in self.pieces if q.vertical != p.vertical and self.over(q, p)
        ]
        spots = [room / 2 + way * i * room / 200 for i in range(100) for way in (1, -1)]
        spots = [spot for spot in spots if half <= spot <= room - half] or [room / 2]

        def free(spot: float) -> float:
            return min(half, *(abs(at - spot) for at in taken), half)

        best = max(spots, key=free)  # the first of equals, so the nearest to the middle
        return best, free(best)

    def over(self, q: Placed, duct: Placed) -> bool:
        """Whether the leader or the number of a rail or a duct lies over another duct."""
        middle = _middle(duct)
        start, end = _span(q)
        side = self.side_of(q)
        if side == "middle":
            return start - 4 * self.em < middle < start
        return middle < start if side == "start" else middle > end

    def device(self, p: Placed, device: Device) -> None:
        self.out.append(
            Rect("device", p.x, p.y, p.width, p.height, mark=self.marks.get(device, ""))
        )
        if device.bracket:
            self.crossed(p.x, p.y, p.width, p.height)
        self.look(p, device)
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

    def look(self, p: Placed, device: Device) -> None:
        part = device.part
        if not part or not part.look:
            return
        for shape in LOOKS[part.look](part.width, part.height, part.ways):
            for i in range(device.count):
                along = i * part.width
                if p.vertical:
                    self.out.append(turned(shape, p.x, p.y + along, p.width))
                else:
                    self.out.append(moved(shape, p.x + along, p.y))

    def name(self, p: Placed, device: Device) -> None:
        text = device.tag + (f" ({device.count})" if device.count > 1 else "")
        if not self.with_label(p, text, device.label):
            self.tag(p, text)
            if device.label:
                self.unplaced.append(device)

    def crossed(self, x: float, y: float, wide: float, high: float) -> None:
        """The sign of an end bracket."""
        right, bottom = x + wide, y + high
        self.out.append(Rect("device", x, y, wide, high))
        self.out.append(Line("unit", ((x, y), (right, bottom))))
        self.out.append(Line("unit", ((x, bottom), (right, y))))

    def tag(self, p: Placed, text: str) -> None:
        """The tag, turned if the device is narrow, or above it if it is too narrow for that."""
        em = self.em
        letters = CAPITAL * len(text)
        x, y = p.x + p.width / 2, p.y + p.height / 2
        flat = min(1.1 * em, 0.92 * p.width / letters, 0.8 * p.height)
        turned = min(1.1 * em, 0.92 * p.height / letters, 0.8 * p.width)
        if max(flat, turned) < 0.6 * em and not p.vertical:
            half = CAPITAL * len(text) * 0.45 * em
            # Above the taller devices beside it too, so that it hides none of them.
            beside = [
                q.y
                for q in self.layout.placed
                if isinstance(q.item, Device)
                and _meets(_wide(q, 0), (x - half, x + half))
                and _meets(_wide(q, 1), _wide(p, 1))
            ]
            top = min(beside) - 1.1 * em
            # And above the space that a neighbor keeps free, if there is room, for its text.
            for k in [k for k in self.out if isinstance(k, Rect) and k.style == "keep"]:
                hides = _meets((k.x, k.x + k.width), (x - half, x + half))
                if hides and k.y < top + 0.5 * em < k.y + k.height + em:
                    higher = k.y - 0.7 * em
                    box = (x - half, higher - 0.45 * em, x + half, higher + 0.45 * em)
                    top = higher if self.is_free(box, p) else top
            wide = CAPITAL * (len(text) + 1) * 0.9 * em
            brackets = [d for d in self.marked_devices() if d.bracket]
            crowded = any(
                q is not p
                and q.line is None
                and abs(q.x + q.width / 2 - x) < wide
                and q.width < em
                and q.item not in brackets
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
            self.out.append(Text("tag", x, y, text, size, turned=turn, halo=_lined(p)))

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

    @property
    def pieces(self) -> list[Placed]:
        return [p for p in self.layout.placed if not isinstance(p.item, Device)]

    def side_of(self, p: Placed) -> End:
        """The side from which no other rail or duct hides this one: left or top is the start. If
        none hides it at all, the nearer side.
        """
        start, end = _span(p)
        others = [_span(q) for q in self.pieces if q.vertical == p.vertical and q is not p]
        before = any(b <= start + NEAR for _, b in others)
        after = any(a >= end - NEAR for a, _ in others)
        if before and after:
            return "middle"
        if before or after:
            return "end" if before else "start"
        panel = self.layout.panel
        far = (panel.height if p.vertical else panel.width) - end
        return "end" if not isinstance(p.item, Rail) and far < start - NEAR else "start"

    def leaders(self) -> None:
        """A thin line from the edge of the panel to each rail and duct that has its number there."""
        panel = self.layout.panel
        for p in self.pieces:
            side, middle = self.side_of(p), _middle(p)
            start, end = _span(p)
            if side == "middle":
                continue
            far = panel.height if p.vertical else panel.width
            a, b = (0.0, start) if side == "start" else (end, far)
            ends = ((middle, a), (middle, b)) if p.vertical else ((a, middle), (b, middle))
            self.out.append(Line("dim", ends))
        for at, edge, side in self.edges:
            far = panel.height if edge.vertical else panel.width
            a, b = (0.0, edge.start) if side == "start" else (edge.end, far)
            ends = ((at, a), (at, b)) if edge.vertical else ((a, at), (b, at))
            self.out.append(Line("dim", ends))

    def ordinates(self, vertical: bool, end: str) -> float:
        """The numbers on one side of the panel. Return how far they reach from it."""
        em = self.em
        found: dict[tuple[float, str], None] = {}
        for p in self.pieces:
            if p.vertical == vertical and self.side_of(p) == end:
                what = "center of rail" if isinstance(p.item, Rail) else "center of duct"
                if isinstance(p.item, Rail) and self.beside_rail(p) is None:
                    what += f", cut {self.size(cut_of(self.layout, p))}"
                found[_middle(p), what] = None
        for at, edge_of, side in self.edges:
            if edge_of.vertical == vertical and side == end:
                found[at, edge_of.what] = None
        if not found:
            return 0.0
        way = -1 if end == "start" else 1
        edge = 0.0 if end == "start" else self.bottom if vertical else self.right
        # A turned text reads from the bottom up, so it starts at the panel when it is above it.
        anchor = "start" if vertical == (end == "start") else "end"
        jog = 1.6 * em

        def spot_at(along: float, out: float) -> tuple[float, float]:
            return (along, edge + way * out) if vertical else (edge + way * out, along)

        for at, spot, what in _spread(found, 2.1 * em):
            self.out.append(Line("dim", (spot_at(at, 0), spot_at(at, jog / 2), spot_at(spot, jog))))
            number, detail = (spot_at(spot + n * em, jog + 0.3 * em) for n in (-0.45, 0.5))
            self.out.append(Text("size", *number, self.size(at), em, anchor, turned=vertical))
            self.out.append(Text("detail", *detail, what, 0.65 * em, anchor, turned=vertical))
        longest = max(len(what) for _, what in found)
        return jog + 0.3 * em + max(4 * em, LETTER * longest * 0.65 * em)

    def inside_ordinates(self) -> None:
        """The numbers of the rails and ducts in the middle, each at the start of its own."""
        em = self.em
        for p in self.pieces:
            if self.side_of(p) != "middle":
                continue
            middle, out = _middle(p), _span(p)[0] - 0.3 * em
            # A text that is turned starts at the bottom, so this one goes up from its duct.
            anchor = "start" if p.vertical else "end"
            lines = [("size", self.size(middle), 0.9 * em)]
            if isinstance(p.item, Rail) and self.beside_rail(p) is None:
                lines.append(("detail", f"cut {self.size(cut_of(self.layout, p))}", 0.65 * em))
            for i, (style, text, size) in enumerate(lines):
                at = middle + (0.0 if len(lines) == 1 else (-0.4, 0.5)[i] * em)
                spot = (at, out) if p.vertical else (out, at)
                self.out.append(Text(style, *spot, text, size, anchor, p.vertical, halo=True))

    def keep_free(self, p: Placed, device: Device) -> None:
        """The space that a device needs to be used, with what needs it."""
        needs = needs_of(device.part)
        right, bottom = p.x + p.width, p.y + p.height
        sides: tuple[tuple[Side, float | None], ...] = (
            ("above", needs.above),
            ("below", needs.below),
            ("left", needs.left),
            ("right", needs.right),
        )
        low = {c.side for c in self.low if c.device is device}
        why, told, untold = needs.why.removeprefix("its "), False, []
        for side, need in sides:
            if not need:
                continue
            place = (_TURNED if p.vertical else _FLAT)[side]
            x, y, wide, high = {
                "top": (p.x, p.y - need, p.width, need),
                "bottom": (p.x, bottom, p.width, need),
                "left": (p.x - need, p.y, need, p.height),
                "right": (right, p.y, need, p.height),
            }[place]
            self.out.append(Rect("keep", x, y, wide, high))
            if side not in low and self.fit_text(f"keep free: {why}", x, y, wide, high):
                told = True
                continue
            if side not in low:
                self.fit_text("keep free", x, y, wide, high)
            untold.append(side)
        if untold and not told:
            where = " and ".join(untold)
            self.kept.append(f"Keep the space {where} {device.tag} free: {why}.")

    def fit_text(self, text: str, x: float, y: float, wide: float, high: float) -> bool:
        """Put a text in a box, on as many lines as it needs, unless it gets too small to read."""
        size = 0.62 * self.em
        while size > 0.5 * self.em:
            lines = _wrap(text, 0.92 * wide / (LETTER * size))
            widest = max(len(line) for line in lines)
            if widest * LETTER * size <= wide and len(lines) * 1.2 * size <= 0.9 * high:
                top = y + high / 2 - (len(lines) - 1) * 0.6 * size
                for i, line in enumerate(lines):
                    self.out.append(Text("detail", x + wide / 2, top + i * 1.2 * size, line, size))
                return True
            size *= 0.93
        return False

    def gaps(self) -> None:
        """The gaps between the devices of a rail, from device to device. An end bracket stands in
        its gap, so a gap that brackets fill has no number.
        """
        spots = {p.item: p for p in self.layout.placed}
        for rail, placed in spots.items():
            if not isinstance(rail, Rail):
                continue
            line = placed.line or 0.0
            last: tuple[float, float] | None = None  # the end of the last device, and its reach
            filled = past = 0.0  # by brackets since then, and how far they reach
            for p in (spots[d] for d in rail.devices):
                start, size = (p.y, p.height) if p.vertical else (p.x, p.width)
                reach = line - (p.x if p.vertical else p.y)
                if isinstance(p.item, Device) and p.item.bracket:
                    filled, past = filled + size, max(past, reach)
                    continue
                if last and start - last[0] - filled > UNITS["in"] / 32:
                    self.gap(line, last, (start, reach), past, placed.vertical)
                last, filled, past = (start + size, reach), 0.0, 0.0

    def beside_rail(self, p: Placed) -> float | None:
        """Where there is room for a dimension along a rail: below its devices, or else above them.
        Beside a vertical one, that is at the right or the left.
        """
        em, (start, end) = self.em, _span(p)
        axis = 0 if p.vertical else 1

        def across(q: Placed) -> tuple[float, float]:
            return (q.x, q.x + q.width) if p.vertical else (q.y, q.y + q.height)

        own = [p, *(q for q in self.layout.placed if q.item in getattr(p.item, "items", ()))]
        low, high = min(across(q)[0] for q in own), max(across(q)[1] for q in own)
        ends = [
            across(q)
            for q in self.layout.placed
            if q not in own and _meets(_wide(q, 1 - axis), (start, end))
        ]
        panel = self.layout.panel
        after = min(
            [a for a, _ in ends if a >= high - NEAR], default=(panel.width, panel.height)[axis]
        )
        before = max([b for _, b in ends if b <= low + NEAR], default=0.0)
        # The numbers of the low clearances are halfway in their gaps, and each has two lines.
        taken: dict[bool, list[float]] = {False: [], True: []}
        spots = {q.item: q for q in own}
        for c in self.low:
            if c.device in spots and c.side in ("above", "below"):
                place = (_TURNED if p.vertical else _FLAT)[c.side]
                far = place in ("bottom", "right")
                edge = across(spots[c.device])[far]
                taken[far].append(edge + (c.free / 2 if far else -c.free / 2))

        def clear(at: float, far: bool) -> bool:
            return all(abs(at - t) > 1.4 * em for t in taken[far])

        steps = [0.8 + 0.1 * i for i in range(60)]
        for step in steps:
            if step * em + 0.5 * em < after - high and clear(high + step * em, True):
                return high + step * em
        if not p.vertical and self.has_gaps(p):
            return None  # their numbers are above it
        for step in steps:
            if step * em + 0.5 * em < low - before and clear(low - step * em, False):
                return low - step * em
        return None

    def has_gaps(self, p: Placed) -> bool:
        devices = [q for q in self.layout.placed if q.item in getattr(p.item, "items", ())]
        ends = sorted(_wide(q, int(p.vertical)) for q in devices)
        return any(b[0] - a[1] > NEAR for a, b in zip(ends, ends[1:], strict=False))

    def rail_lengths(self) -> None:
        """The length to cut each rail to, along the rail, from its start to its end."""
        em = self.em
        for p in self.pieces:
            if not isinstance(p.item, Rail) or (at := self.beside_rail(p)) is None:
                continue
            start, cut = cut_span(self.layout, p)
            half = RAIL_WIDTH / 2
            side = half if at > _middle(p) else -half
            tip = at + (0.4 * em if at > _middle(p) else -0.4 * em)

            def spot(along: float, out: float, turned: bool = p.vertical) -> tuple[float, float]:
                return (out, along) if turned else (along, out)

            for end in (start, start + cut):
                self.out.append(Line("dim", (spot(end, _middle(p) + side), spot(end, tip))))
            self.span("dim", spot(start, at), spot(start + cut, at))
            text = f"rail, cut {self.size(cut)}"
            size = min(0.8 * em, 0.8 * cut / (LETTER * len(text)))
            where = self.free_along(p, start, cut, LETTER * len(text) * size / 2)
            self.out.append(
                Text("size", *spot(where, at), text, size, turned=p.vertical, halo=True)
            )

    def free_along(self, rail: Placed, start: float, cut: float, half: float) -> float:
        """The place along a rail's dimension that is nearest to its middle, and clear of the numbers
        of the low clearances that cross it.
        """
        spots = {p.item: p for p in self.layout.placed}
        own = [spots[c.device] for c in self.low if c.device in getattr(rail.item, "items", ())]
        taken = [p.y + p.height / 2 if rail.vertical else p.x + p.width / 2 for p in own]
        middle = start + cut / 2
        tries = [middle + way * i * cut / 200 for i in range(100) for way in (1, -1)]
        for spot in tries:
            inside = start + half <= spot <= start + cut - half
            if inside and all(abs(spot - t) > half + 1.6 * self.em for t in taken):
                return spot
        return middle

    # ---- Parts that are screwed to the panel ----

    @property
    def edges(self) -> list[tuple[float, _Edge, End]]:
        """The left and the top edge of each part that is screwed to the panel, with the side of the
        panel from which the fewest devices are in the way. Parts in a row share a number.
        """
        panel = self.layout.panel
        found: dict[tuple[bool, float], list[Placed]] = {}
        for p in self.layout.placed:
            if isinstance(p.item, Device) and isinstance(p.item.part, ScrewedDown):
                for vertical, at in ((True, p.x), (False, p.y)):
                    found.setdefault((vertical, round(at, 3)), []).append(p)
        out: list[tuple[float, _Edge, End]] = []
        for (vertical, at), some in found.items():
            axis = 1 if vertical else 0
            spans = [_wide(p, axis) for p in some]
            start, end = min(a for a, _ in spans), max(b for _, b in spans)
            others = [
                _wide(q, axis)
                for q in self.layout.placed
                if isinstance(q.item, Device)
                and q not in some
                and _wide(q, 1 - axis)[0] < at < _wide(q, 1 - axis)[1]
            ]
            far = panel.height if vertical else panel.width
            before = (sum(b <= start + NEAR for _, b in others), start)
            after = (sum(a >= end - NEAR for a, _ in others), far - end)
            tags = [p.item.tag for p in some if isinstance(p.item, Device)]
            names = tags[0] if len(tags) == 1 else f"{tags[0]} to {tags[-1]}"
            if len(tags) == 2:
                names = f"{tags[0]} and {tags[1]}"
            what = f"{'left' if vertical else 'top'} of {names}"
            out.append(
                (at, _Edge(vertical, what, start, end), "start" if before <= after else "end")
            )
        return out

    # ---- What the devices are for ----

    def with_label(self, p: Placed, tag: str, label: str) -> bool:
        """The tag of a device with its label below it, or both turned if the device is narrow."""
        em = self.em
        if not label:
            return False
        halo = _lined(p)
        x, y, small = p.x + p.width / 2, p.y + p.height / 2, 0.62 * em
        size = min(1.1 * em, 0.92 * p.width / (CAPITAL * len(tag)))
        lines = _wrap(label, 0.94 * p.width / (LETTER * small))
        wide = max(len(line) for line in lines) * LETTER * small
        high = size + 0.75 * em * len(lines)
        if size >= 0.6 * em and wide <= 0.96 * p.width and high <= 0.9 * p.height:
            top = y if high / 2 + 0.375 * em * len(lines) < 0.45 * p.height else y - high / 4
            self.out.append(Text("tag", x, top, tag, size, halo=halo))
            for i, line in enumerate(lines):
                at = top + 0.5 * size + (0.55 + 0.75 * i) * em
                self.out.append(Text("detail", x, at, line, small, halo=halo))
            return True
        size = min(1.1 * em, 0.5 * p.width, 0.92 * p.height / (CAPITAL * len(tag)))
        small = min(0.62 * em, 0.36 * p.width, 0.96 * p.height / (LETTER * len(label)))
        if size < 0.6 * em or small < 0.55 * em:
            return False
        left = x - (size + 1.15 * small) / 2
        self.out.append(Text("tag", left + size / 2, y, tag, size, turned=True, halo=halo))
        at = left + size + 0.65 * small
        self.out.append(Text("detail", at, y, label, small, turned=True, halo=halo))
        return True

    def labels(self) -> None:
        """The labels that have no room in their device: above it, or else in the notes."""
        places = {p.item: p for p in self.layout.placed}
        self.unplaced = [d for d in self.unplaced if not self.label_above(places[d], d.label)]

    def label_above(self, p: Placed, text: str) -> bool:
        em, x = self.em, p.x + p.width / 2
        size = 0.62 * em
        above = [
            t.y - t.size / 2
            for t in self.out
            if isinstance(t, Text) and t.style == "tag" and t.x == x and t.y < p.y and not t.turned
            if t.text.startswith(getattr(p.item, "tag", ""))
        ]
        for room in (max(p.width, 5 * em), 8 * em):
            lines = _wrap(text, room / (LETTER * size))
            wide = max(len(line) for line in lines) * LETTER * size
            low = min(above) - 0.1 * em if above else p.y - 0.4 * em  # above its tag
            box = (x - wide / 2, low - 0.75 * em * len(lines), x + wide / 2, low)
            if self.is_free(box, p):
                for i, line in enumerate(lines):
                    at = box[1] + (i + 0.5) * 0.75 * em
                    self.out.append(Text("detail", x, at, line, size, halo=True))
                return True
        return False

    def is_free(self, box: tuple[float, float, float, float], own: Placed) -> bool:
        """Whether a box hides no device, duct, number or other label."""
        boxes = [
            (q.x, q.y, q.x + q.width, q.y + q.height)
            for q in self.layout.placed
            if q is not own and not isinstance(q.item, Rail)
        ]
        boxes += [_box(t) for t in self.out if isinstance(t, Text)]
        boxes += [
            (k.x, k.y, k.x + k.width, k.y + k.height)
            for k in self.out
            if isinstance(k, Rect) and k.style == "keep"
        ]
        panel = self.layout.panel
        inside = box[0] >= 0 and box[1] >= 0 and box[2] <= panel.width and box[3] <= panel.height
        return inside and not any(
            box[0] < b[2] and b[0] < box[2] and box[1] < b[3] and b[1] < box[3] for b in boxes
        )

    def gap(
        self,
        line: float,
        a: tuple[float, float],
        b: tuple[float, float],
        brackets: float,
        vertical: bool,
    ) -> None:
        """A gap from the edge of one device to the edge of the next, each with how far the device
        reaches from the line. It is above the brackets, or at the left of them, so that its arrows
        end at the devices.
        """
        em, text = self.em, self.size(b[0] - a[0])
        free = b[0] - a[0]
        inside = free > LETTER * len(text) * 0.9 * em + 1.4 * em
        # What is too narrow for its number has it past both devices, so that it hides neither.
        out = max(brackets, RAIL_WIDTH / 2) if inside else max(a[1], b[1])
        out += 0.7 * em

        def at(along: float, across: float) -> tuple[float, float]:
            """`across` is up from the line, or to the left of a vertical one."""
            return (line - across, along) if vertical else (along, line - across)

        for edge, reach in (a, b):
            if out + 0.3 * em > reach:
                self.out.append(Line("dim", (at(edge, reach), at(edge, out + 0.4 * em))))
        if free > 1.2 * em:
            self.span("dim", at(a[0], out), at(b[0], out))
        else:  # the arrows point at the gap from outside
            n = 0.45 * em
            for edge, way in ((a[0], -1), (b[0], 1)):
                self.out.append(Line("dim", (at(edge, out), at(edge + way * 2.2 * n, out))))
                tips = [at(edge + way * n, out + s * n / 2) for s in (-1, 1)]
                self.out.append(Line("dim", (tips[0], at(edge, out), tips[1])))
        where = at((a[0] + b[0]) / 2, out if inside else out + 0.75 * em)
        size = 0.9 * em if inside else 0.8 * em
        self.out.append(Text("size", *where, text, size, turned=vertical, halo=True))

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
        for c in self.low:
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
            upright = x == p.x + p.width / 2
            panel = self.layout.panel  # as the finding prints them
            text = (bare(panel, free), f"of {bare(panel, self.should(c))}")
            one, small = " ".join(text), 0.8 * self.em
            long = LETTER * len(one) * small
            if upright and 2.8 * small > free > 1.1 * small:
                # Two lines would hide the arrow, so one line goes beside it.
                box = (x + 0.5 * small, y - small / 2, x + 0.5 * small + long, y + small / 2)
                if self.is_free(box, p):
                    self.out.append(Text("low-size", box[0], y, one, small, "start", halo=True))
                    continue
            if not upright and free < LETTER * len(text[1]) * small + small:
                size = min(small, 0.9 * free)
                self.out.append(Text("low-size", x, y, one, size, turned=True, halo=True))
                continue
            across = p.width if upright else free
            size = min(small, across / (LETTER * max(len(t) for t in text)))
            for line, move in zip(text, (-0.55, 0.55), strict=True):
                self.out.append(Text("low-size", x, y + move * size, line, size, halo=True))

    @property
    def low(self) -> list[Clearance]:
        return [c for f in self.layout.findings if f.level != "info" for c in f.clearances]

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
        # Where every number starts, and what stays free along the edges.
        self.out.append(Circle("origin", 0, 0, 0.35 * em))
        self.out.append(Text("size", -0.5 * em, -0.8 * em, "0,0", 0.8 * em, "end"))
        if m := panel.margin:
            x, low = panel.width / 2, panel.height
            self.span("dim", (x, low - m), (x, low))
            text = f"{self.size(m)} margin all round"
            self.out.append(Text("size", x + 0.6 * em, low - m / 2, text, 0.75 * em, "start"))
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
            text = f"DOES NOT FIT. DO NOT BUILD. It needs at least {needs} {panel.units}, and has {has}."
        elif errors:
            text = f"DO NOT BUILD. {count} error{'s' * (count > 1)}, listed at the right."
        else:
            style, count = "warning-banner", len(warnings)
            text = f"{count} warning{'s' * (count > 1)}, listed at the right."
            if all(f.clearances for f in warnings):
                count = len({c.device for f in warnings for c in f.clearances})
                has = "device has" if count == 1 else "devices have"
                text = f"{count} {has} less space than recommended."
            text = f"CHECK WITH THE DESIGNER FIRST. {text}"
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
                lists.append(("Holes to mark. Choose the drill for your screws", drilled))
        if len(crowded := self.low_rows()) > 1:
            lists.insert(0, (LESS, crowded))
        tables = [(name, rows, _columns(rows, small)) for name, rows in lists]
        wide = max(34 * em, *(sum(columns) for _, _, columns in tables))
        y = 0.0
        self.out.append(
            Text("head", x, y + 0.8 * em, panel.title or "Back panel", 1.7 * em, "start")
        )
        y += 2.6 * em
        size = f"{self.size(panel.width)} x {self.size(panel.height)} {panel.units}"
        about = [("Panel", f"{panel.name}, {size}" if panel.name else size)]
        about.append(("Sizes", "inches" if panel.units == "in" else "mm"))
        shrunk = ", smaller to fit" if self.layout.shrunk else ""
        about += [
            ("Spacing", self.spacing() + shrunk),
            *((k, v) for k, v in panel.stated.items() if v),
        ]
        for name, value in about:
            self.out.append(Text("head", x, y, name, small, "start"))
            self.out.append(Text("text", x + 6 * em, y, value, small, "start"))
            y += 1.4 * small
        y += 0.6 * em
        for level, name in (("error", "Errors"), ("warning", "Warnings")):
            found = [f for f in self.findings(level) if level == "error" or not f.clearances]
            if found := [f.text for f in found]:
                style = "error-text" if level == "error" else "low-size"
                y = self.lines(name, style, found, x, y, wide, small)
        for name, rows, columns in tables:
            y = self.table(name, rows, columns, x, y, wide, small)
        if notes := self.notes():
            y = self.lines("Notes", "head", notes, x, y, wide, small)
        return wide, y

    def low_rows(self) -> list[Row]:
        """Each clearance that is small, and devices with the same one together. An error says its
        own in words.
        """
        rows: dict[Row, list[str]] = {}
        for c in [c for n in ("warning", "info") for f in self.findings(n) for c in f.clearances]:
            has, should = (show(self.layout.panel, mm) for mm in (c.free, self.should(c)))
            shop = c.free < c.asked - NEAR and not (c.spacing.makers and c.maker > c.asked - 1e-6)
            side = c.where.removeprefix("to the ").removesuffix(" of")
            rows.setdefault((side, has, should, "the shop" if shop else "its maker"), []).append(
                c.device.tag
            )
        head: Row = ("Tag", "Side", "Has", "Recommended", "By")
        return [head, *((" ".join(tags), *row) for row, tags in rows.items())]

    def spacing(self) -> str:
        panel = self.layout.panel
        for name in SPACINGS[panel.units]:
            if panel.spacing == _spacing(name, panel.units):
                return name
        return "the shop's own"

    def part_rows(self) -> list[Row]:
        brackets = {d.name for d in self.marked_devices() if d.bracket and not d.tag}
        rows: list[Row] = []
        for name, count, what, tags in parts(self.layout)[1:]:
            sign = BRACKET if name in brackets else ""
            rows.append((tags or sign, count, name or "not chosen yet", what))
        return [("Tag", "Qty", "Part", ""), *rows]

    def marked_devices(self) -> list[Device]:
        return [p.item for p in self.layout.placed if isinstance(p.item, Device)]

    def cut_rows(self) -> list[Row]:
        """Each length to cut, with the opening that it drops into if it is cut short for that."""
        count: Counter[tuple[bool, str, float, float]] = Counter()
        for p in self.pieces:
            cut, room = cut_of(self.layout, p), _span(p)[1] - _span(p)[0]
            rail = isinstance(p.item, Rail)
            kind = p.item.type if isinstance(p.item, Rail) else p.item.size  # ty: ignore
            opening = room if room - cut > NEAR else 0.0
            count[rail, kind, -round(cut, 3), round(opening, 3)] += 1
        rows: list[Row] = []
        for rail, kind, cut, opening in sorted(count):
            name = f"{kind} mm rail" if rail else f"{kind} {self.layout.panel.units} duct"
            fits = self.size(opening) if opening else ""
            rows.append((count[rail, kind, cut, opening], self.size(-cut), fits, name))
        return [("Qty", "Cut to", "Fits in", ""), *rows]

    def hole_rows(self) -> list[Row]:
        """One hole of each part from the corner, and the others from that one, as its maker gives
        them. Two numbers that are each rounded to 1/16 don't give the space between two holes.
        """
        rows: list[Row] = [("Tag", "First hole", "", "The others, from it", "Hole in the part")]
        for p in self.layout.placed:
            holes = sorted(holes_of(p), key=lambda hole: (hole[1], hole[0]))
            if holes and isinstance(p.item, Device) and isinstance(p.item.part, ScrewedDown):
                part = p.item.part
                slot = "not given"
                if part.slot:
                    wide, high = (_own(part, mm) for mm in part.slot)
                    slot = f"{wide} round" if wide == high else f"{wide} wide, {high} high"
                x, y = holes[0]
                first = (f"{self.size(x)} from left", f"{self.size(y)} from top")
                rows.append((p.item.tag, *first, _from_first(part, holes), slot))
        return rows

    def notes(self) -> list[str]:
        """What someone has to do, and can't see on the drawing."""
        layout = self.layout
        out = list(layout.panel.notes)
        for device in self.marked_devices():
            if what := needs_of(device.part).unmeasured:
                out.append(f"Check {device.tag} by hand: {what}, and its size isn't known.")
            if self.fits and isinstance(device.part, ScrewedDown) and not device.part.holes:
                out.append(f"Mark the holes of {device.tag} from the part itself.")
        out += self.kept if self.fits else []
        out += [f"{device.tag}: {device.label}" for device in self.unplaced]
        if self.fits and any(row[2] for row in self.cut_rows()[1:]):
            out.append(
                "What has a size under Fits in is cut shorter than its opening. Center it there."
            )
        if self.fits and not layout.panel.bolts:
            out.append("Mark the panel's bolts first. This layout doesn't know where they are.")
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


@dataclass(frozen=True)
class _Edge:
    """The left or the top edge of parts that are screwed to the panel."""

    vertical: bool  # a left edge is a vertical line
    what: str
    start: float  # of the parts, along the edge
    end: float


def _own(part: ScrewedDown, mm: float) -> str:
    """A size in the unit that the part gives its sizes in."""
    return f"{round(mm / part.unit, 1 if part.units == 'mm' else 3):g} {part.units}"


def _from_first(part: ScrewedDown, holes: list[tuple[float, float]]) -> str:
    """Where the other holes of a part are from its first one, in its own unit."""
    x, y = holes[0]
    steps = [(round(a - x, 3), round(b - y, 3)) for a, b in holes]

    def say(across: float, down: float) -> str:
        words = [f"{_own(part, abs(across))} {'right' if across > 0 else 'left'}"] if across else []
        return ", ".join([*words, *([f"{_own(part, down)} down"] if down else [])])

    columns, lines = ({step[a] for step in steps} for a in (0, 1))
    if len(holes) == 4 and len(columns) == len(lines) == 2:  # the corners of a rectangle
        return f"{say(max(columns), 0)} and {say(0, max(lines))}"
    return "; ".join(say(*step) for step in steps[1:])


def _wide(p: Placed, axis: int) -> tuple[float, float]:
    """Where an item starts and ends, across the panel (0) or down (1)."""
    return (p.y, p.y + p.height) if axis else (p.x, p.x + p.width)


def _meets(a: tuple[float, float], b: tuple[float, float]) -> bool:
    return a[0] < b[1] - NEAR and b[0] < a[1] - NEAR


def _box(t: Text) -> tuple[float, float, float, float]:
    """The space that a text takes, about."""
    long, high = LETTER * len(t.text) * t.size, t.size
    before = {"start": 0.0, "middle": long / 2, "end": long}[t.anchor]
    if t.turned:
        return t.x - high / 2, t.y - long + before, t.x + high / 2, t.y + before
    return t.x - before, t.y - high / 2, t.x - before + long, t.y + high / 2


def _lined(p: Placed) -> bool:
    """Whether a device has lines behind its tag: its look, its holes, or those between terminals."""
    device = p.item
    if not isinstance(device, Device):
        return False
    return device.count > 1 or bool(holes_of(p)) or bool(device.part and device.part.look)


_FLAT = {"above": "top", "below": "bottom", "left": "left", "right": "right"}
_TURNED = {"above": "right", "below": "left", "left": "top", "right": "bottom"}


def _middle(p: Placed) -> float:
    """The centerline of a rail or a duct."""
    if p.line is not None:
        return p.line
    return p.x + p.width / 2 if p.vertical else p.y + p.height / 2


def _span(p: Placed) -> tuple[float, float]:
    """Where a rail or a duct starts and ends, along itself."""
    return (p.y, p.y + p.height) if p.vertical else (p.x, p.x + p.width)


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
