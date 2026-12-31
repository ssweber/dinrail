"""Turn the tree of a layout into positions, in mm from the panel's top left corner.

This never judges a layout. It records what `_check` needs: the free space on each side of a device,
and how much the layout runs over the panel.

**Room.** Each item needs room along each axis. A rail needs, on each side of its centerline, the
largest `reach + gap` of its devices. A gap is the larger of what the two neighbors ask for. Between
a rail and a duct only the devices ask. Between two rails with no duct, the first rail takes the gap
and the second takes none, so it isn't counted twice.

**Grid.** The room of each item is rounded up to the panel's grid, so rails and ducts land on it. What
is left over is shared in steps of the grid.

**Grow.** What is left over is shared by `grow`. A rail with no length grows along itself, and a row
or a column grows if something in it does. If nothing grows, the space stays free at the end.

**Pins.** A rail or a duct with `at=` cuts its row or column in two at its centerline. Each part is solved on
its own. The pin always holds: too little room shrinks the rail's gaps, and each device that loses
part of its gap gets a warning. A rail before it knows nothing of that, so the distance between the
devices of two rails is measured at the end.

**Vertical rails** turn a quarter turn clockwise. The first device is at the top, and what was the
top of a device faces right.

**Fit.** On a panel that is too small for the recommended gaps, the largest gaps to a duct give way
first: none is larger than the largest size with which it all fits. They stop at the tight spacing.
What doesn't fit then keeps its size and runs past the right or the bottom edge.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, replace
from math import ceil, floor
from typing import TypeVar

from ._gaps import (
    ENDS,
    UPRIGHT,
    Face,
    GapRules,
    Neighbors,
    height_of,
    needs_of,
    reach,
    sides_across,
    width_of,
)
from ._layout import NEAR, Clearance, Layout, Placed, Side
from ._parts import INCH
from ._tree import (
    BOLT_ROOM,
    RAIL_WIDTH,
    SPACINGS,
    UNITS,
    BackPanel,
    Box,
    Device,
    Duct,
    Node,
    Rail,
    Spacer,
    X,
    Y,
)

STEP = {"in": 1 / 16, "mm": 1.0}  # of the largest gap, on a panel that is too small
DUCT_END = 3 * INCH  # how much of a duct's end may go to clear a bolt
EPS = 1e-6


@dataclass
class _Piece:
    """A share of a row or a column: an item, or the half of a rail on one side of its line."""

    child: int
    size: float
    grow: float
    pin: float | None = None  # the position at which this piece ends
    rigid: bool = False  # a duct, or a row or a column: it has no gap that could give way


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
    solver = _Solver(panel)
    full = solver.solve()
    if not any(full.over):
        return full
    step = STEP[panel.units] * UNITS[panel.units]
    least = round(SPACINGS[panel.units]["tight"].duct * UNITS[panel.units] / step)
    largest = solver.largest
    most: list[float | None] = [None, None]
    for axis in (X, Y):
        if not full.over[axis]:
            continue
        most[axis] = least * step
        if _Solver(panel, (most[X], most[Y])).solve().over[axis] >= full.over[axis] - NEAR:
            most[axis] = None  # It is something else that takes the space, such as a pinned rail.
            continue
        low, high = least, max(least, ceil(largest / step))  # in steps
        while low < high:  # the largest that fits, or else the least
            middle = (low + high + 1) // 2
            most[axis] = middle * step
            if _Solver(panel, (most[X], most[Y])).solve().over[axis]:
                high = middle - 1
            else:
                low = middle
        most[axis] = low * step
    return _Solver(panel, (most[X], most[Y])).solve()


@dataclass
class _Solver:
    panel: BackPanel
    most: tuple[float | None, float | None] = (None, None)  # the largest gap to a duct, by axis
    placed: list[Placed] = field(default_factory=list)
    clearances: list[Clearance] = field(default_factory=list)
    crowded: list[tuple[Rail, float]] = field(default_factory=list)
    clashes: list[tuple[Rail | Duct, float]] = field(default_factory=list)
    over: list[float] = field(default_factory=lambda: [0.0, 0.0])
    screwed: list[tuple] = field(default_factory=list)  # to the panel: their places and neighbors
    largest: float = 0.0  # of the gaps that anything asks for

    def __post_init__(self) -> None:
        self.rules = tuple(GapRules(self.panel.margin, most) for most in self.most)

    def solve(self) -> Layout:
        panel, m = self.panel, self.panel.margin
        size = (panel.width - 2 * m, panel.height - 2 * m)
        edges: tuple[Neighbors, Neighbors] = (("edge",), ("edge",))
        self._place(panel.body, (m, m), size, (edges, edges))
        self._around_screwed()
        self._measure()
        for bolt in panel.bolts:
            self.placed = [_clear(p, bolt, self._up) for p in self.placed]
        return Layout(
            panel,
            tuple(_even(p) for p in self.placed),
            tuple(_even(c) for c in self.clearances),
            (round(self.over[X], 6), round(self.over[Y], 6)),
            tuple(self.crowded),
            tuple(self.clashes),
            self._tallest() if self.over[Y] else None,
            most=self.most,
        )

    # ---- The grid ----

    def _up(self, mm: float) -> float:
        grid = self.panel.grid
        return ceil((mm - NEAR) / grid) * grid if grid else mm

    def _down(self, mm: float) -> float:
        grid = self.panel.grid
        return floor((mm + NEAR) / grid) * grid if grid else mm

    # ---- Neighbors ----

    def _faces(self, node: Node, axis: int, end: int) -> Neighbors:
        """What a node turns to its neighbor at the start (0) or the end (1) of an axis."""
        if isinstance(node, Duct):
            return ("duct",)
        if isinstance(node, Device):
            sides = UPRIGHT if axis == Y else ENDS
            return (Face(node.part, sides[end], self.panel.spacing),)
        if isinstance(node, Rail):
            if axis != node.along:
                return tuple(
                    Face(d.part, sides_across(node)[end], node.spacing) for d in node.devices
                )
            last = node.held[-1:] if end else node.held[:1]
            return tuple(Face(d.part, ENDS[end], node.spacing) for d in last)
        if isinstance(node, Box):
            items = [i for i in node.items if not isinstance(i, Spacer)]
            if axis == node.along:
                items = items[-1:] if end else items[:1]
            return tuple(f for i in items for f in self._faces(i, axis, end))
        return ()

    def _neighbors(
        self, box: Box, index: int, before: Neighbors, after: Neighbors
    ) -> tuple[Neighbors, Neighbors]:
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

    def _halves(self, rail: Rail, before: Neighbors, after: Neighbors) -> tuple[float, float]:
        """The room that a rail needs on each side of its centerline."""
        if not rail.devices:
            half = self._up(RAIL_WIDTH / 2)
            return half, half
        first, second = sides_across(rail)
        rules = self.rules[1 - rail.along]
        parts = [d.part for d in rail.devices]
        return (
            self._up(
                max(reach(p, first) + rules.between(p, first, rail.spacing, before) for p in parts)
            ),
            self._up(
                max(reach(p, second) + rules.between(p, second, rail.spacing, after) for p in parts)
            ),
        )

    def _run(self, rail: Rail, before: Neighbors, after: Neighbors) -> _Run:
        """An end bracket asks for nothing. It takes its width out of the gap that it stands in, so
        the devices on both sides of it are still neighbors. It stays out of the space that a part
        can't do without.
        """
        rules = self.rules[rail.along]
        gaps, grow, widths = [0.0], [0.0], []
        previous: Device | None = None
        filled = 0.0  # since the previous device, by spacers and brackets
        since = 0.0  # since the last bracket, by spacers
        brackets: list[int] = []  # the gaps before them
        for item in rail.items:
            if isinstance(item, Spacer):
                gaps[-1] += item.size
                grow[-1] += item.grow
                filled += item.size
                since += item.size
                continue
            if item.bracket:
                if previous is not None and not brackets:
                    keep = max(0.0, (needs_of(previous.part).right or 0.0) - since)
                    gaps[-1] += keep
                    filled += keep
                brackets.append(len(gaps) - 1)
                filled += width_of(item)
                since = 0.0
            else:
                if brackets:
                    keep = max(0.0, (needs_of(item.part).left or 0.0) - since)
                    gaps[-1] += keep
                    filled += keep
                others = (
                    before if previous is None else (Face(previous.part, "right", rail.spacing),)
                )
                short = rules.between(item.part, "left", rail.spacing, others) - filled
                # Brackets stay with their devices, so what is missing goes on their far side.
                slot = len(gaps) - 1
                if previous is None and brackets:
                    slot = brackets[0]
                elif len(brackets) > 1:
                    slot = brackets[-1]
                gaps[slot] += max(0.0, short)
                previous, filled, since, brackets = item, 0.0, 0.0, []
            widths.append(width_of(item))
            gaps.append(0.0)
            grow.append(0.0)
        if previous is not None:
            short = rules.between(previous.part, "right", rail.spacing, after) - filled
            gaps[-1] += max(0.0, short)
        return _Run(gaps, grow, widths)

    def _need(self, node: Node, axis: int, before: Neighbors, after: Neighbors) -> float:
        if isinstance(node, Spacer):
            return self._up(node.size)
        if isinstance(node, Duct):
            return 0.0 if axis == node.along else self._up(node.width)
        if isinstance(node, Device):
            first, second = UPRIGHT if axis == Y else ENDS
            size = height_of(node) if axis == Y else width_of(node)
            shop = self.panel.spacing
            rules = self.rules[axis]
            before_it = rules.between(node.part, first, shop, before)
            return self._up(size + before_it + rules.between(node.part, second, shop, after))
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
            isinstance(i, Rail | Duct) and i.along != box.along and i.at is not None
            for i in box.items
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
        sides: tuple[tuple[Neighbors, Neighbors], tuple[Neighbors, Neighbors]],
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
        body = (width_of(node), height_of(node))
        corner = []
        for axis, names in ((X, ENDS), (Y, UPRIGHT)):
            rules = self.rules[axis]
            before = rules.between(node.part, names[0], self.panel.spacing, sides[axis][0])
            after = rules.between(node.part, names[1], self.panel.spacing, sides[axis][1])
            spare = size[axis] - body[axis] - before - after
            self._overflow(axis, -spare)
            corner.append(start[axis] + before + max(0.0, spare) / 2)
        self.placed.append(Placed(node, corner[X], corner[Y], *body))
        self.screwed.append((self.placed[-1], sides))

    def _place_box(self, box: Box, start, size, sides) -> None:
        axis, other = box.along, 1 - box.along
        neighbors = [self._neighbors(box, i, *sides[axis]) for i in range(len(box.items))]
        pieces: list[_Piece] = []
        for i, item in enumerate(box.items):
            if isinstance(item, Rail) and item.along != axis:
                first, second = self._halves(item, *neighbors[i])
                pieces.append(_Piece(i, first, item.grow / 2, item.at))
                pieces.append(_Piece(i, second, item.grow / 2))
            elif isinstance(item, Duct) and item.at is not None:
                pieces.append(_Piece(i, item.width / 2, 0, item.at, rigid=True))
                pieces.append(_Piece(i, item.width / 2, 0, rigid=True))
            else:
                need = self._need(item, axis, *neighbors[i])
                rigid = isinstance(item, Duct | Box | Device)
                pieces.append(_Piece(i, need, self._share(item, axis), rigid=rigid))
        end = start[axis] + size[axis]
        lengths = self._share_out(box, pieces, start[axis], end)
        self._overflow(axis, start[axis] + sum(lengths) - end)
        at = start[axis]
        for i, item in enumerate(box.items):
            length = sum(n for piece, n in zip(pieces, lengths, strict=True) if piece.child == i)
            place = (at, start[other]) if axis == X else (start[other], at)
            room = (length, size[other]) if axis == X else (size[other], length)
            around = (neighbors[i], sides[other]) if axis == X else (sides[other], neighbors[i])
            if isinstance(item, Duct) and item.at is not None:
                # What is before it may reach into it, and the pin holds all the same.
                length, at = item.width, item.at - item.width / 2
                place = (at, start[other]) if axis == X else (start[other], at)
                room = (length, size[other]) if axis == X else (size[other], length)
            self._place(item, place, room, around)
            at += length

    def _share_out(self, box: Box, pieces: list[_Piece], start: float, end: float) -> list[float]:
        """The length of each piece, after the space that is left is shared."""
        lengths = [p.size for p in pieces]
        first, begin, after_pin = 0, start, False
        for last, piece in enumerate(pieces):
            if piece.pin is None:
                continue
            part = range(first, last + 1)
            spare = piece.pin - begin - sum(lengths[i] for i in part)
            soft = [i for i in part if not pieces[i].rigid]
            if spare < 0:
                # The pins hold, so the gaps next to them give way.
                ends = {soft[0], soft[-1]} if soft and after_pin else set(soft[-1:])
                for i in ends:
                    lengths[i] += spare / len(ends)
                if not ends:
                    lengths[last] += spare
                    item = box.items[piece.child]
                    if spare < -NEAR and isinstance(item, Rail | Duct):
                        self.clashes.append((item, -spare))
            elif not self._add_spare(pieces, lengths, part, spare):
                # Free space belongs to the rail that it is next to, and not to a duct.
                lengths[soft[-1] if soft else last] += spare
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
            self.crowded.append((rail, at - start[along]))

        half = RAIL_WIDTH / 2
        flat = rail.along == X
        spot = (start[X], line - half) if flat else (line - half, start[Y])
        body = (length, RAIL_WIDTH) if flat else (RAIL_WIDTH, length)
        self.placed.append(Placed(rail, *spot, *body, line=line, vertical=not flat))
        side = sides_across(rail)[0]
        for device, at in zip(rail.devices, spots, strict=True):
            top = line - reach(device.part, side)
            wide, high = width_of(device), height_of(device)
            box = (at, top, wide, high) if flat else (top, at, high, wide)
            self.placed.append(Placed(device, *box, vertical=not flat))

        rooms = (line - start[across], start[across] + room - line)
        for name, free, others in zip(sides_across(rail), rooms, sides[across], strict=True):
            for device in rail.devices:
                self._record(rail, device, name, free - reach(device.part, name), others)
        along_it = [
            (device, at, width)
            for device, at, width in zip(rail.devices, spots, run.widths, strict=True)
            if not device.bracket
        ]
        if along_it:
            (first_one, at, _), (last_one, last_at, wide) = along_it[0], along_it[-1]
            room = start[along] + size[along] - last_at - wide
            self._record(rail, first_one, "left", at - start[along], sides[along][0])
            self._record(rail, last_one, "right", room, sides[along][1])

    def _overflow(self, axis: int, amount: float) -> None:
        if amount > NEAR:
            self.over[axis] = max(self.over[axis], amount)

    def _record(
        self, rail: Rail | None, device: Device, side: Side, free: float, others: Neighbors
    ) -> None:
        if not others:
            return  # The neighbor counts this gap.
        clearance = self._clearance(rail, device, side, free, others)
        self.largest = max(self.largest, clearance.asked)
        if device.bracket:
            # It asks for nothing, so the devices on the two rails say what is between them.
            others = tuple(o for o in others if not isinstance(o, Face))
            if not others:
                return
            clearance = self._clearance(rail, device, side, free, others)
        self.clearances.append(clearance)

    def _clearance(
        self, rail: Rail | None, device: Device, side: Side, free: float, others: Neighbors
    ) -> Clearance:
        part, along = device.part, rail.along if rail else X
        rules = self.rules[along if side in ENDS else 1 - along]
        spacing = rail.spacing if rail else self.panel.spacing
        here = Face(part, side, spacing)
        theirs = [
            rules.maker(o.part, o.side, here) or 0.0
            for o in others
            if isinstance(o, Face) and o.spacing.makers
        ]
        return Clearance(
            rail,
            device,
            side,
            free,
            need=max(rules.need(part, side, o) for o in others),
            asked=rules.between(part, side, spacing, others),
            full=GapRules(rules.margin).between(part, side, spacing, others),
            maker=max((rules.maker(part, side, o) or 0.0) for o in others),
            spacing=spacing,
            other_maker=max(theirs, default=0.0),
            outside=self.panel.margin if all(o == "edge" for o in others) else 0.0,
        )

    def _measure(self) -> None:
        """The real distance from each device on a rail to what faces it: a device, a duct or the
        edge. The space that its rail got is only a share of that, and a pin or an empty row can make
        it wrong. And a part that is screwed down counts its own gaps, but not what its neighbor
        needs.
        """
        owner = {d: p.item for p in self.placed if isinstance(p.item, Rail) for d in p.item.devices}
        known = {(c.device, c.side): i for i, c in enumerate(self.clearances)}
        gone: set[int] = set()

        def faced(q: Placed, axis: int, end: int) -> Face:
            """The side that a device turns to what is before (1) or after it (0)."""
            assert isinstance(q.item, Device)
            rail = owner.get(q.item)
            if rail is None:
                return Face(q.item.part, (ENDS, UPRIGHT)[axis][1 - end], self.panel.spacing)
            sides = ENDS if rail.along == axis else sides_across(rail)
            return Face(q.item.part, sides[1 - end], rail.spacing)

        def measured(placed: Placed, device: Device, rail: Rail, axis: int, end: int) -> None:
            across = axis != rail.along
            side = (sides_across(rail) if across else ENDS)[end]
            facing = self._facing(placed, axis, end)
            if across:
                facing = [(free, q) for free, q in facing if owner.get(q.item) is not rail]
            at = known.get((device, side))
            if not facing or isinstance(facing[0][1].item, Duct):
                if not across:
                    return
                (low, high), margin = _along(placed, axis), self.panel.margin
                far = (self.panel.width, self.panel.height)[axis] - margin - high
                free = facing[0][0] if facing else (low - margin, far)[end]
                real = self._clearance(rail, device, side, free, ("duct" if facing else "edge",))
                if at is not None and facing and free < low - high:
                    gone.add(
                        at
                    )  # The whole device is over it, so how far it reaches means nothing.
                elif at is not None:
                    self.clearances[at] = real
                elif -NEAR < free < max(real.asked, real.need) - NEAR:
                    self.clearances.append(real)  # Nothing else says it.
                return
            its_rail = owner.get(facing[0][1].item)
            if its_rail is rail:
                return
            if its_rail is None:
                facing = facing[:1]
            else:
                facing = [(free, q) for free, q in facing if owner.get(q.item) is its_rail]
            if facing[0][0] < -NEAR:
                if at is not None and across and its_rail:
                    gone.add(at)  # They lie over each other, which is a finding of its own.
                return
            each = [
                self._clearance(rail, device, side, free, (faced(q, axis, end),))
                for free, q in facing
            ]
            real = min(each, key=lambda c: c.free - max(c.asked, c.need))
            useless = real.free < real.need - NEAR
            short = across and its_rail is not None and real.free < real.asked - NEAR
            if at is not None:
                said = self.clearances[at]
                if (
                    (across and (its_rail or real.free > said.free))
                    or (useless and said.free >= said.need - NEAR)
                    or (short and said.free >= said.asked - NEAR)
                ):
                    self.clearances[at] = real
            elif useless or (short and its_rail and its_rail.along == axis):
                self.clearances.append(real)  # The other one can't say this about its own gap.

        for placed in self.placed:
            device = placed.item
            if isinstance(device, Device) and not device.bracket and (rail := owner.get(device)):
                for axis in (X, Y):
                    for end in (0, 1):
                        measured(placed, device, rail, axis, end)
        self.clearances = [c for i, c in enumerate(self.clearances) if i not in gone]

    def _facing(self, placed: Placed, axis: int, end: int) -> list[tuple[float, Placed]]:
        """The ducts and devices before (0) or after (1) an item along an axis, and how far away they
        are. The nearest is first.
        """
        low, high = _along(placed, axis)
        out: list[tuple[float, Placed]] = []
        for q in self.placed:
            if q is placed or isinstance(q.item, Rail):
                continue
            if not _overlap(_along(q, 1 - axis), _along(placed, 1 - axis)):
                continue
            a, b = _along(q, axis)
            if (a + b > low + high) if end else (a + b < low + high):
                out.append((a - high if end else low - b, q))
        return sorted(out, key=lambda one: one[0])

    def _around_screwed(self) -> None:
        """The free space around the parts that are screwed to the panel. It goes to the nearest item
        on each side, past any spacer, so everything has to have its place first.
        """
        for placed, sides in self.screwed:
            device = placed.item
            assert isinstance(device, Device)
            for axis, names in ((X, ENDS), (Y, UPRIGHT)):
                low, high = _along(placed, axis)
                margin, end = self.panel.margin, (self.panel.width, self.panel.height)[axis]
                before, after = low - margin, end - margin - high  # if nothing is on that side
                beside = [
                    _along(q, axis)
                    for q in self.placed
                    if q is not placed and _overlap(_along(q, 1 - axis), _along(placed, 1 - axis))
                ]
                middle = (low + high) / 2
                before = min((low - b for a, b in beside if (a + b) / 2 < middle), default=before)
                after = min((a - high for a, b in beside if (a + b) / 2 > middle), default=after)
                for name, free, others in zip(names, (before, after), sides[axis], strict=True):
                    self._record(None, device, name, free, others)

    def _tallest(self) -> tuple[float, Device] | None:
        """The height of the rail that takes the most, and the device that causes it."""
        best: tuple[float, float, Device] | None = None

        def visit(node: Node, sides: tuple[Neighbors, Neighbors]) -> None:
            nonlocal best
            if isinstance(node, Box):
                for i, item in enumerate(node.items):
                    visit(item, self._neighbors(node, i, *sides) if node.along == Y else sides)
            elif isinstance(node, Rail) and node.along == X and node.devices:
                names = sides_across(node)
                total = sum(self._halves(node, *sides))
                for device in node.devices:
                    for side, others in zip(names, sides, strict=True):
                        room = reach(device.part, side) + self.rules[Y].between(
                            device.part, side, node.spacing, others
                        )
                        if best is None or (total, room) > best[:2]:
                            best = (total, room, device)

        visit(self.panel.body, (("edge",), ("edge",)))
        return None if best is None else (best[0], best[2])


T = TypeVar("T", Placed, Clearance)


def _along(placed: Placed, axis: int) -> tuple[float, float]:
    """Where an item starts and ends along an axis."""
    if axis == X:
        return placed.x, placed.x + placed.width
    return placed.y, placed.y + placed.height


def _overlap(a: tuple[float, float], b: tuple[float, float]) -> bool:
    return a[0] < b[1] - NEAR and b[0] < a[1] - NEAR


def _even(record: T) -> T:
    """Drop what the sums leave behind the sixth decimal. It differs between versions of Python, and
    it would show in a drawing where a number is just between two others.
    """
    numbers = {k: round(v, 6) for k, v in vars(record).items() if isinstance(v, float)}
    return replace(record, **numbers)


def on_bolt(placed: Placed, bolt: tuple[float, float]) -> bool:
    """Whether an item takes the room of a bolt's nut."""
    low, size = (placed.x, placed.y), (placed.width, placed.height)
    return all(
        low[a] < bolt[a] + BOLT_ROOM - EPS and low[a] + size[a] > bolt[a] - BOLT_ROOM + EPS
        for a in (X, Y)
    )


def _clear(placed: Placed, bolt: tuple[float, float], up: Callable[[float], float]) -> Placed:
    """Shorten a duct so that it stops short of a bolt, if that takes only its end."""
    if not isinstance(placed.item, Duct) or not on_bolt(placed, bolt):
        return placed
    axis = placed.item.along
    spot, body = [placed.x, placed.y], [placed.width, placed.height]
    from_start = bolt[axis] + BOLT_ROOM - spot[axis]
    from_end = spot[axis] + body[axis] - bolt[axis] + BOLT_ROOM
    cut = up(min(from_start, from_end))
    if cut > min(DUCT_END, body[axis]):
        return placed
    body[axis] -= cut
    if from_start <= from_end:
        spot[axis] += cut
    return Placed(placed.item, *spot, *body, vertical=placed.vertical, shortened=True)
