"""Turn the tree of a layout into positions and findings, in mm from the panel's top left corner.

**Room.** Each item needs room along each axis. A rail needs, on each side of its centerline, the
largest `reach + gap` of its devices. A gap is the larger of what the two neighbors ask for. Between
a rail and a duct only the devices ask. Between two rails with no duct, the first rail takes the gap
and the second takes none, so it isn't counted twice.

A gap comes from three places: what the maker recommends (`Gaps`), what the shop likes (`Spacing`),
and what the part can't do without (`Needs`). The spacing says which of the first two counts. The
third always does.

**Grid.** The room of each item is rounded up to the panel's grid, so rails and ducts land on it. What
is left over is shared in steps of the grid.

**Grow.** What is left over is shared by `grow`. A rail with no length grows along itself, and a row
or a column grows if something in it does. If nothing grows, the space stays free at the end.

**Pins.** A rail with `at=` cuts its row or column in two at its centerline. Each part is solved on
its own. The pin always holds: too little room shrinks the rail's gaps, and each device that loses
part of its gap gets a warning.

**Vertical rails** turn a quarter turn clockwise. The first device is at the top, and what was the
top of a device faces right.

What doesn't fit keeps its size and runs past the right or the bottom edge.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from math import ceil, floor
from typing import Literal

from ._parts import INCH, Gaps, Needs, PanelPart, RailPart
from ._tree import (
    BOLT_ROOM,
    RAIL_WIDTH,
    UNITS,
    BackPanel,
    Box,
    Device,
    Duct,
    Node,
    Rail,
    Site,
    Spacer,
    Spacing,
    X,
    Y,
)

Part = RailPart | PanelPart | None
Side = Literal["above", "below", "left", "right"]
ENDS: tuple[Side, Side] = ("left", "right")

UNKNOWN = 1 * INCH  # stands in for each size of a part that has none: drawn, and an error
DUCT_END = 3 * INCH  # how much of a duct's end may go to clear a bolt
EPS = 1e-6
NEAR = 0.1  # less than anyone can measure on a panel, and more than makers lose by rounding


@dataclass(frozen=True)
class Finding:
    level: Literal["error", "warning", "info"]
    text: str
    site: Site

    def __str__(self) -> str:
        return f"{self.site}: {self.level}: {self.text}"


@dataclass(frozen=True)
class Placed:
    """An item at its position. `line` is the centerline of a rail: y, or x if it is vertical."""

    item: Duct | Rail | Device
    x: float
    y: float
    width: float
    height: float
    line: float | None = None
    vertical: bool = False
    shortened: bool = False  # a duct that stops short of a bolt


@dataclass(frozen=True)
class Layout:
    panel: BackPanel
    placed: tuple[Placed, ...]
    findings: tuple[Finding, ...]


@dataclass(frozen=True)
class _Face:
    """The side that a device turns to its neighbor."""

    part: Part
    side: Side
    spacing: Spacing


_Neighbor = Literal["duct", "edge"] | _Face
_Neighbors = tuple[_Neighbor, ...]


@dataclass
class _Piece:
    """A share of a row or a column: an item, or the half of a rail on one side of its line."""

    child: int
    size: float
    grow: float
    pin: float | None = None  # the position at which this piece ends


@dataclass
class _Run:
    """The devices of a rail, with `gaps[i]` before device i and the last gap after them all."""

    gaps: list[float]
    grow: list[float]
    widths: list[float]

    @property
    def size(self) -> float:
        return sum(self.gaps) + sum(self.widths)


def arrange(panel: BackPanel) -> Layout:
    return _Solver(panel).solve()


def reach(part: Part, side: Side) -> float:
    """How far a part on a rail reaches from the centerline."""
    if part is None:
        return UNKNOWN
    if isinstance(part, PanelPart):
        return part.height / 2
    return part.above if side == "above" else part.below


def width_of(device: Device) -> float:
    return (device.part.width if device.part else UNKNOWN) * device.count


def _height_of(device: Device) -> float:
    return device.part.height if device.part else 2 * UNKNOWN


def _gaps_of(part: Part) -> Gaps:
    return part.gaps if isinstance(part, RailPart) else Gaps()


def _needs_of(part: Part) -> Needs:
    return part.needs if isinstance(part, RailPart) else Needs()


def _shop_gap(part: Part, spacing: Spacing) -> float:
    terminal = isinstance(part, RailPart) and part.terminal
    return spacing.terminals if terminal else spacing.duct


def _no_makers_gap(part: Part) -> bool:
    gaps = _gaps_of(part)
    return part is not None and gaps.above is None and gaps.below is None and gaps.duct is None


def _across(rail: Rail) -> tuple[Side, Side]:
    """The sides of the devices that face the start and the end of the axis across the rail."""
    return ("above", "below") if rail.along == X else ("below", "above")


def _biggest(*values: float | None) -> float | None:
    return max((v for v in values if v is not None), default=None)


@dataclass
class _Solver:
    panel: BackPanel
    placed: list[Placed] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    over: list[float] = field(default_factory=lambda: [0.0, 0.0])
    under: dict[str, list[str]] = field(default_factory=dict)

    def solve(self) -> Layout:
        panel, m = self.panel, self.panel.margin
        size = (panel.width - 2 * m, panel.height - 2 * m)
        edges: tuple[_Neighbors, _Neighbors] = (("edge",), ("edge",))
        self._check_devices(panel.body, on_rail=False, tags={})
        self._place(panel.body, (m, m), size, (edges, edges))
        self._warn_under_makers()
        self._check_fit()
        self._clear_bolts()
        return Layout(panel, tuple(self.placed), tuple(self.findings))

    # ---- The grid ----

    def _up(self, mm: float) -> float:
        grid = self.panel.grid
        return ceil((mm - NEAR) / grid) * grid if grid else mm

    def _down(self, mm: float) -> float:
        grid = self.panel.grid
        return floor((mm + NEAR) / grid) * grid if grid else mm

    # ---- Gaps ----

    def _maker(self, part: Part, side: Side, other: _Neighbor) -> float | None:
        """The gap that a part's maker recommends to a neighbor on one side of it."""
        gaps = _gaps_of(part)
        own = {"above": gaps.above, "below": gaps.below}.get(side, gaps.beside)
        if other == "edge":
            # The makers mean the wall of the enclosure, which is no closer than the panel's edge.
            wall = _biggest(own, gaps.door)
            return None if wall is None else max(0.0, wall - self.panel.margin)
        if other == "duct":
            return _biggest(own if side in ("above", "below") else None, gaps.duct) or own
        hot = isinstance(other, _Face) and other.part is not None and other.part.heat
        return _biggest(own, gaps.beside_heat if hot else None)

    def _need_beside(self, part: Part, side: Side, other: _Neighbor) -> float:
        """The space that a part can't do without on one side of it."""
        need = getattr(_needs_of(part), side) or 0.0
        return max(0.0, need - self.panel.margin) if other == "edge" else need

    def _ask(self, part: Part, side: Side, spacing: Spacing, other: _Neighbor) -> float:
        """The gap that a part asks for on one side of it."""
        maker, need = self._maker(part, side, other), self._need_beside(part, side, other)
        shop = 0.0 if other == "edge" or side in ENDS else _shop_gap(part, spacing)
        if maker is None:
            return max(shop, need)
        if spacing.makers:
            return max(maker, need)
        if other == "duct" or side not in ENDS:
            # Tight, but a hot neighbor keeps its distance.
            hot = isinstance(other, _Face) and other.part is not None and other.part.heat
            heat = (_gaps_of(part).beside_heat or 0.0) if hot else 0.0
            maker = max(heat, min(maker, _shop_gap(part, spacing)))
        return max(maker, need)

    def _gap(self, part: Part, side: Side, spacing: Spacing, others: _Neighbors) -> float:
        """The larger of what a part and each of its neighbors ask for."""
        asked = [0.0]
        for other in others:
            asked.append(self._ask(part, side, spacing, other))
            if isinstance(other, _Face):
                here = _Face(part, side, spacing)
                asked.append(self._ask(other.part, other.side, other.spacing, here))
        return max(asked)

    def _faces(self, node: Node, axis: int, end: int) -> _Neighbors:
        """What a node turns to its neighbor at the start (0) or the end (1) of an axis."""
        if isinstance(node, Duct):
            return ("duct",)
        if isinstance(node, Device):
            sides: tuple[Side, Side] = ("above", "below") if axis == Y else ENDS
            return (_Face(node.part, sides[end], self.panel.spacing),)
        if isinstance(node, Rail):
            if axis != node.along:
                return tuple(_Face(d.part, _across(node)[end], node.spacing) for d in node.devices)
            last = node.devices[-1:] if end else node.devices[:1]
            return tuple(_Face(d.part, ENDS[end], node.spacing) for d in last)
        if isinstance(node, Box):
            items = [i for i in node.items if not isinstance(i, Spacer)]
            if axis == node.along:
                items = items[-1:] if end else items[:1]
            return tuple(f for i in items for f in self._faces(i, axis, end))
        return ()

    def _neighbors(
        self, box: Box, index: int, before: _Neighbors, after: _Neighbors
    ) -> tuple[_Neighbors, _Neighbors]:
        """The neighbors of an item along its row or column."""
        items, axis = box.items, box.along
        previous = [i for i in items[:index] if not isinstance(i, Spacer)]
        following = [i for i in items[index + 1 :] if not isinstance(i, Spacer)]
        if previous:
            # A device or a rail already took the gap to this item.
            before = tuple(f for f in self._faces(previous[-1], axis, 1) if f == "duct")
        if following:
            after = self._faces(following[0], axis, 0)
        return before, after

    # ---- Room ----

    def _halves(self, rail: Rail, before: _Neighbors, after: _Neighbors) -> tuple[float, float]:
        """The room that a rail needs on each side of its centerline."""
        if not rail.devices:
            half = self._up(RAIL_WIDTH / 2)
            return half, half
        first, second = _across(rail)
        parts = [d.part for d in rail.devices]
        return (
            self._up(
                max(reach(p, first) + self._gap(p, first, rail.spacing, before) for p in parts)
            ),
            self._up(
                max(reach(p, second) + self._gap(p, second, rail.spacing, after) for p in parts)
            ),
        )

    def _run(self, rail: Rail, before: _Neighbors, after: _Neighbors) -> _Run:
        gaps, grow, widths = [0.0], [0.0], []
        previous: Device | None = None
        for item in rail.items:
            if isinstance(item, Spacer):
                gaps[-1] += item.size
                grow[-1] += item.grow
                continue
            others = before if previous is None else (_Face(previous.part, "right", rail.spacing),)
            gaps[-1] = max(gaps[-1], self._gap(item.part, "left", rail.spacing, others))
            widths.append(width_of(item))
            gaps.append(0.0)
            grow.append(0.0)
            previous = item
        if previous is not None:
            gaps[-1] = max(gaps[-1], self._gap(previous.part, "right", rail.spacing, after))
        return _Run(gaps, grow, widths)

    def _need(self, node: Node, axis: int, before: _Neighbors, after: _Neighbors) -> float:
        if isinstance(node, Spacer):
            return self._up(node.size)
        if isinstance(node, Duct):
            return 0.0 if axis == node.along else self._up(node.width)
        if isinstance(node, Device):
            first, second = ("above", "below") if axis == Y else ENDS
            size = _height_of(node) if axis == Y else width_of(node)
            shop = self.panel.spacing
            before_it = self._gap(node.part, first, shop, before)
            return self._up(size + before_it + self._gap(node.part, second, shop, after))
        if isinstance(node, Rail):
            if axis == node.along:
                return self._up(max(node.length or 0.0, self._run(node, before, after).size))
            return 0.0 if node.at is not None else sum(self._halves(node, before, after))
        if axis != node.along:
            needs = [
                self._need(i, axis, before, after) for i in node.items if not isinstance(i, Spacer)
            ]
            return max(needs, default=0.0)
        if self._pinned(node):
            return 0.0  # A pin decides where things go, so this takes the room that it gets.
        return sum(
            self._need(item, axis, *self._neighbors(node, i, before, after))
            for i, item in enumerate(node.items)
        )

    def _pinned(self, box: Box) -> bool:
        return any(
            isinstance(i, Rail) and i.along != box.along and i.at is not None for i in box.items
        )

    def _grows(self, node: Node, axis: int) -> bool:
        if isinstance(node, Rail):
            if axis == node.along:
                return node.length is None
            return node.at is not None or node.grow > 0
        if isinstance(node, Box):
            if axis == node.along:
                return self._pinned(node) or any(self._share(i, axis) for i in node.items)
            return any(self._grows(i, axis) for i in node.items)
        return False

    def _share(self, node: Node, axis: int) -> float:
        """The `grow` of an item along the row or column that it is in."""
        if isinstance(node, Spacer):
            return node.grow
        if isinstance(node, Rail):
            return float(self._grows(node, axis)) if axis == node.along else node.grow
        if isinstance(node, Box):
            return node.grow or float(self._grows(node, axis))
        return 0.0

    # ---- Positions ----

    def _place(
        self,
        node: Node,
        start: tuple[float, float],
        size: tuple[float, float],
        sides: tuple[tuple[_Neighbors, _Neighbors], tuple[_Neighbors, _Neighbors]],
    ) -> None:
        if isinstance(node, Duct):
            self.placed.append(Placed(node, *start, *size, vertical=node.along == Y))
        elif isinstance(node, Device):
            self._place_device(node, start, size, sides)
        elif isinstance(node, Rail):
            self._place_rail(node, start, size, sides)
        elif isinstance(node, Box):
            self._place_box(node, start, size, sides)

    def _place_device(self, node: Device, start, size, sides) -> None:
        body = (width_of(node), _height_of(node))
        corner = []
        for axis, names in ((X, ENDS), (Y, ("above", "below"))):
            before = self._gap(node.part, names[0], self.panel.spacing, sides[axis][0])
            after = self._gap(node.part, names[1], self.panel.spacing, sides[axis][1])
            spare = size[axis] - body[axis] - before - after
            self._overflow(axis, -spare)
            corner.append(start[axis] + before + max(0.0, spare) / 2)
        self.placed.append(Placed(node, corner[X], corner[Y], *body))

    def _place_box(self, box: Box, start, size, sides) -> None:
        axis, other = box.along, 1 - box.along
        neighbors = [self._neighbors(box, i, *sides[axis]) for i in range(len(box.items))]
        pieces: list[_Piece] = []
        for i, item in enumerate(box.items):
            if isinstance(item, Rail) and item.along != axis:
                first, second = self._halves(item, *neighbors[i])
                pieces.append(_Piece(i, first, item.grow / 2, item.at))
                pieces.append(_Piece(i, second, item.grow / 2))
            else:
                need = self._need(item, axis, *neighbors[i])
                pieces.append(_Piece(i, need, self._share(item, axis)))
        end = start[axis] + size[axis]
        lengths = self._share_out(pieces, start[axis], end)
        self._overflow(axis, start[axis] + sum(lengths) - end)
        at = start[axis]
        for i, item in enumerate(box.items):
            length = sum(n for piece, n in zip(pieces, lengths, strict=True) if piece.child == i)
            place = (at, start[other]) if axis == X else (start[other], at)
            room = (length, size[other]) if axis == X else (size[other], length)
            around = (neighbors[i], sides[other]) if axis == X else (sides[other], neighbors[i])
            self._place(item, place, room, around)
            at += length

    def _share_out(self, pieces: list[_Piece], start: float, end: float) -> list[float]:
        """The length of each piece, after the space that is left is shared."""
        lengths = [p.size for p in pieces]
        first, begin, after_pin = 0, start, False
        for last, piece in enumerate(pieces):
            if piece.pin is None:
                continue
            part = range(first, last + 1)
            spare = piece.pin - begin - sum(lengths[i] for i in part)
            if spare < 0:
                # The pins hold, so the gaps next to them give way.
                ends = {first, last} if after_pin else {last}
                for i in ends:
                    lengths[i] += spare / len(ends)
            elif not self._add_spare(pieces, lengths, part, spare):
                lengths[last] += spare
            first, begin, after_pin = last + 1, piece.pin, True
        part = range(first, len(pieces))
        self._add_spare(pieces, lengths, part, end - begin - sum(lengths[i] for i in part))
        return lengths

    def _add_spare(
        self, pieces: list[_Piece], lengths: list[float], part: range, spare: float
    ) -> bool:
        total = sum(pieces[i].grow for i in part)
        if spare <= 0 or not total:
            return False
        target = spare + sum(lengths[i] for i in part)
        for i in part:
            lengths[i] += self._down(spare * pieces[i].grow / total)
        # What the grid left over goes to the last piece that grows.
        last = max(i for i in part if pieces[i].grow)
        lengths[last] += target - sum(lengths[i] for i in part)
        return True

    def _place_rail(self, rail: Rail, start, size, sides) -> None:
        along, across = rail.along, 1 - rail.along
        first, second = self._halves(rail, *sides[across])
        room = size[across]
        spare_half = self._down((room - first - second) / 2)
        line = start[across] + first + spare_half if rail.at is None else rail.at
        run = self._run(rail, *sides[along])
        length = max(size[along], run.size) if rail.length is None else rail.length
        self._overflow(along, run.size - size[along])
        self._overflow(along, length - size[along])
        spare = max(0.0, min(length, size[along]) - run.size)
        total = sum(run.grow)
        at, spots = start[along], []
        for gap, grow, width in zip(run.gaps, run.grow, run.widths, strict=False):
            at += gap + (spare * grow / total if total else 0.0)
            spots.append(at)
            at += width
        if rail.length is not None and at - start[along] > rail.length + EPS:
            self._find(
                "error",
                f"The rail is {self._show(rail.length)} long, and its devices need "
                f"{self._show(at - start[along])}.",
                rail.site,
            )

        half = RAIL_WIDTH / 2
        flat = rail.along == X
        spot = (start[X], line - half) if flat else (line - half, start[Y])
        body = (length, RAIL_WIDTH) if flat else (RAIL_WIDTH, length)
        self.placed.append(Placed(rail, *spot, *body, line=line, vertical=not flat))
        side = _across(rail)[0]
        for device, at in zip(rail.devices, spots, strict=True):
            top = line - reach(device.part, side)
            wide, high = width_of(device), _height_of(device)
            box = (at, top, wide, high) if flat else (top, at, high, wide)
            self.placed.append(Placed(device, *box, vertical=not flat))

        rooms = (line - start[across], start[across] + room - line)
        for name, free, others in zip(_across(rail), rooms, sides[across], strict=True):
            for device in rail.devices:
                self._check_room(rail, device, name, free - reach(device.part, name), others)
        if spots:
            last = start[along] + size[along] - spots[-1] - run.widths[-1]
            self._check_room(
                rail, rail.devices[0], "left", spots[0] - start[along], sides[along][0]
            )
            self._check_room(rail, rail.devices[-1], "right", last, sides[along][1])

    # ---- Findings ----

    def _find(self, level: Literal["error", "warning", "info"], text: str, site: Site) -> None:
        self.findings.append(Finding(level, text, site))

    def _show(self, mm: float) -> str:
        if self.panel.units == "in":
            return f"{mm / UNITS['in']:.2f} in"
        return f"{mm:.1f} mm"

    def _size(self, width: float, height: float) -> str:
        return f"{self._show(width).split()[0]} x {self._show(height)}"

    def _overflow(self, axis: int, amount: float) -> None:
        if amount > NEAR:
            self.over[axis] = max(self.over[axis], amount)

    def _check_devices(self, node: Node, *, on_rail: bool, tags: dict[str, Site]) -> None:
        if isinstance(node, Box | Rail):
            for item in node.items:
                self._check_devices(item, on_rail=isinstance(node, Rail), tags=tags)
        if node is self.panel.body:
            self._note_shop_gaps()
        if not isinstance(node, Device):
            return
        if node.tag in tags:
            self._find("error", f"{node.tag} is already placed at {tags[node.tag]}.", node.site)
        tags.setdefault(node.tag, node.site)
        if node.part is None:
            what = f"the part {node.name!r}" if node.name else f"{node.tag}, because it has no part"
            text = f"dinrail has no size for {what}. The drawing shows a stand-in."
            self._find("error", text, node.site)
        elif on_rail and isinstance(node.part, PanelPart):
            text = f"{node.tag} ({node.name}) doesn't clip onto a rail. It is screwed to the panel."
            self._find("error", text, node.site)
        elif not on_rail and isinstance(node.part, RailPart):
            text = f"{node.tag} ({node.name}) clips onto a rail. Put it inside `with dinrail():`."
            self._find("error", text, node.site)

    def _note_shop_gaps(self) -> None:
        gaps: dict[float, list[str]] = {}
        unmeasured: list[Device] = []

        def visit(node: Node, spacing: Spacing) -> None:
            if isinstance(node, Box | Rail):
                for item in node.items:
                    visit(item, node.spacing if isinstance(node, Rail) else spacing)
            elif isinstance(node, Device):
                if _no_makers_gap(node.part):
                    gaps.setdefault(_shop_gap(node.part, spacing), []).append(node.tag)
                if _needs_of(node.part).unmeasured:
                    unmeasured.append(node)

        visit(self.panel.body, self.panel.spacing)
        if gaps:
            each = "; ".join(
                f"{self._show(gap)} for {', '.join(tags)}" for gap, tags in sorted(gaps.items())
            )
            text = f"These have no maker's gap above and below, so they keep the shop's: {each}."
            self._find("info", text, self.panel.site)
        for device in unmeasured:
            what = _needs_of(device.part).unmeasured
            text = f"Check {device.tag} by hand: {what}, and its size isn't known."
            self._find("info", text, device.site)

    def _check_room(
        self, rail: Rail, device: Device, side: Side, free: float, others: _Neighbors
    ) -> None:
        """Compare the free space on one side of a device with what it needs and should have."""
        if not others:
            return  # The neighbor counts this gap.
        part, where = device.part, self._where(rail, side)
        need = max(self._need_beside(part, side, o) for o in others)
        asked = self._gap(part, side, rail.spacing, others)
        maker = max((self._maker(part, side, o) or 0.0) for o in others)
        if free < -NEAR:
            # Along a rail, this means that the layout doesn't fit, which has its own finding.
            if side not in ENDS:
                text = f"{device.tag} reaches {self._show(-free)} into what is next to it."
                self._find("error", text, device.site)
        elif free < need - NEAR:
            text = (
                f"{device.tag} has {self._show(free)} free {where} it, "
                f"and {_needs_of(part).why} can't do with less than {self._show(need)}."
            )
            self._find("error", text, device.site)
        elif free < asked - NEAR and side not in ENDS:
            whose = "maker" if rail.spacing.makers and maker > asked - EPS else "shop"
            text = (
                f"{device.tag} has {self._show(free)} free {where} it. "
                f"By the {whose}'s gap, it should have {self._show(asked)}."
            )
            self._find("warning", text, device.site)
        elif free < maker - NEAR and not rail.spacing.makers:
            numbers = f"{self._show(free).split()[0]} of {self._show(maker)} {where} it"
            self.under.setdefault(device.tag, []).append(numbers)

    def _where(self, rail: Rail, side: Side) -> str:
        """Where a side of a device is on the panel. A vertical rail turns it clockwise."""
        names = ("above", "below", "to the left of", "to the right of")
        turned = ("to the right of", "to the left of", "above", "below")
        sides: tuple[Side, ...] = ("above", "below", *ENDS)
        return (names if rail.along == X else turned)[sides.index(side)]

    def _warn_under_makers(self) -> None:
        if self.under:
            each = "; ".join(f"{tag} has {', '.join(n)}" for tag, n in self.under.items())
            text = f"The tight spacing goes under what the makers recommend: {each}."
            self._find("warning", text, self.panel.site)

    def _check_fit(self) -> None:
        if not any(self.over):
            return
        panel = self.panel
        needs = self._size(panel.width + self.over[X], panel.height + self.over[Y])
        text = (
            f"The layout doesn't fit. It needs a back panel of {needs}, "
            f"and this one is {self._size(panel.width, panel.height)}."
        )
        if self.over[Y]:
            text += self._most_room()
        self._find("error", text, panel.site)

    def _most_room(self) -> str:
        """Name the rail that takes the most height, and the device that causes it."""
        best: tuple[float, float, Device] | None = None

        def visit(node: Node, sides: tuple[_Neighbors, _Neighbors]) -> None:
            nonlocal best
            if isinstance(node, Box):
                for i, item in enumerate(node.items):
                    visit(item, self._neighbors(node, i, *sides) if node.along == Y else sides)
            elif isinstance(node, Rail) and node.along == X and node.devices:
                names = _across(node)
                total = sum(self._halves(node, *sides))
                for device in node.devices:
                    for side, others in zip(names, sides, strict=True):
                        room = reach(device.part, side) + self._gap(
                            device.part, side, node.spacing, others
                        )
                        if best is None or (total, room) > best[:2]:
                            best = (total, room, device)

        visit(self.panel.body, (("edge",), ("edge",)))
        if best is None:
            return ""
        total, _, device = best
        return f" The highest row takes {self._show(total)}, mostly for {device.tag}."

    def _clear_bolts(self) -> None:
        for bolt in self.panel.bolts:
            for i, placed in enumerate(self.placed):
                self.placed[i] = self._clear(placed, bolt)

    def _clear(self, placed: Placed, bolt: tuple[float, float]) -> Placed:
        """Shorten a duct so that it stops short of a bolt. Report anything else on it."""
        low, size = (placed.x, placed.y), (placed.width, placed.height)
        if any(
            low[a] >= bolt[a] + BOLT_ROOM - EPS or low[a] + size[a] <= bolt[a] - BOLT_ROOM + EPS
            for a in (X, Y)
        ):
            return placed
        if isinstance(placed.item, Duct):
            axis = placed.item.along
            from_start = bolt[axis] + BOLT_ROOM - low[axis]
            from_end = low[axis] + size[axis] - bolt[axis] + BOLT_ROOM
            cut = self._up(min(from_start, from_end))
            if cut <= min(DUCT_END, size[axis]):
                spot, body = list(low), list(size)
                body[axis] -= cut
                if from_start <= from_end:
                    spot[axis] += cut
                return Placed(placed.item, *spot, *body, vertical=placed.vertical, shortened=True)
        if any(self.over):
            return placed  # Everything has to move first, so where it lies now says nothing.
        name = {Duct: "The duct", Rail: "The rail"}.get(type(placed.item))
        if isinstance(placed.item, Device):
            name = placed.item.tag
        where = f"{self._show(bolt[X])} from the left and {self._show(bolt[Y])} from the top"
        self._find("error", f"{name} covers the panel's bolt {where}.", placed.item.site)
        return placed
