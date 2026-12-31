"""What the shop cuts, buys and drills, as rows for CSV files."""

from __future__ import annotations

import csv
import io
from collections import Counter
from collections.abc import Iterable
from fractions import Fraction
from math import floor

from ._layout import NEAR, Layout, Placed
from ._parts import OnRail, ScrewedDown
from ._tree import UNITS, Device, Duct, Rail

Row = tuple[str | int, ...]


def cut_of(layout: Layout, placed: Placed) -> float:
    """The length to cut. A rail or a duct between two things is cut short, to drop in."""
    return cut_span(layout, placed)[1]


def cut_span(layout: Layout, placed: Placed) -> tuple[float, float]:
    """Where a rail or a duct starts along itself, and its length. Between two things, it is cut short
    and sits in the middle. With something at one end only, it slides up against that.
    """
    axis = int(placed.vertical)
    start, size = _span(placed, axis)
    if isinstance(placed.item, Rail) and placed.item.length is not None:
        return start, size
    panel = layout.panel
    at_start, at_end = (
        any(_ends_at(placed, other, axis, end) for other in layout.placed) for end in (0, 1)
    )
    cut = size - panel.cut_short if at_start and at_end else size
    if panel.grid:
        cut = floor((cut + NEAR) / panel.grid) * panel.grid
    spare = size - cut
    return start + (spare / 2 if at_start and at_end else spare if at_end else 0.0), cut


def between_ends(layout: Layout, placed: Placed) -> bool:
    """Whether a rail or a duct has something against both of its ends."""
    axis = int(placed.vertical)
    return all(any(_ends_at(placed, o, axis, end) for o in layout.placed) for end in (0, 1))


def _span(placed: Placed, axis: int) -> tuple[float, float]:
    return (placed.y, placed.height) if axis else (placed.x, placed.width)


def _ends_at(placed: Placed, other: Placed, axis: int, end: int) -> bool:
    """Whether the start (0) or the end (1) of an item is against another item."""
    (a, along), (b, other_along) = _span(placed, axis), _span(other, axis)
    (c, across), (d, other_across) = _span(placed, 1 - axis), _span(other, 1 - axis)
    if min(c + across, d + other_across) - max(c, d) <= NEAR:
        return False
    return abs(a + along - b if end else b + other_along - a) < NEAR


def number(layout: Layout, mm: float) -> str:
    """A size in the panel's unit, as the drawing prints it."""
    return on_tape(layout.panel.units, mm)


def on_tape(units: str, mm: float) -> str:
    """A size to 1/16 in, as on a tape measure, or to 0.1 mm."""
    if units == "mm":
        return f"{mm:.1f}".removesuffix(".0")
    steps = floor(mm / UNITS["in"] * 16 + 0.5 + 1e-6)
    whole, rest = divmod(Fraction(steps, 16), 1)
    return " ".join(str(n) for n in (whole, rest) if n) or "0"


def decimal(layout: Layout, mm: float) -> str:
    """A size in the panel's unit, as the lists print it, for a spreadsheet."""
    return f"{mm / UNITS[layout.panel.units]:.3f}".rstrip("0").rstrip(".")


def holes_of(placed: Placed) -> list[tuple[float, float]]:
    """The centers of the holes of a part that is screwed to the panel."""
    part = placed.item.part if isinstance(placed.item, Device) else None
    if not isinstance(part, ScrewedDown):
        return []
    return [(placed.x + x, placed.y + y) for x, y in part.holes]


def cuts(layout: Layout) -> list[Row]:
    """Each length of duct and rail, the longest first."""
    count: Counter[tuple[str, str, str]] = Counter()
    for placed in layout.placed:
        if isinstance(placed.item, Duct):
            count["duct", placed.item.size, decimal(layout, cut_of(layout, placed))] += 1
        elif isinstance(placed.item, Rail):
            count["rail", placed.item.type, decimal(layout, cut_of(layout, placed))] += 1
    order = sorted(count, key=lambda k: (k[0], k[1], -float(k[2])))
    rows: list[Row] = [(*key, layout.panel.units, count[key]) for key in order]
    return [("item", "type", "length", "unit", "count"), *rows]


def parts(layout: Layout) -> list[Row]:
    """Each part number, with how many there are, what it is and the tags."""
    # By part number, and by what it is, because a part may have no number yet.
    tags: dict[tuple[str, str], list[str]] = {}
    count: Counter[tuple[str, str]] = Counter()
    for placed in layout.placed:
        if not isinstance(placed.item, Device):
            continue
        device = placed.item
        key = (device.part_number, device.part.what if device.part else "")
        tags.setdefault(key, []).extend([device.tag] if device.tag else [])
        count[key] += device.count
        if isinstance(device.part, OnRail) and (cover := device.part.cover):
            count[cover.part, cover.what] += 1
        if isinstance(device.part, OnRail) and device.part.socket:
            key = (device.part.socket, "Relay socket")
            tags.setdefault(key, []).append(device.tag)
            count[key] += device.count
    rows: list[Row] = [
        (key[0], count[key], key[1], " ".join(tags.get(key, []))) for key in sorted(count)
    ]
    if layout.panel.name:
        rows.insert(0, (layout.panel.name, 1, "Subpanel", ""))
    return [("part", "count", "what", "tags"), *rows]


def holes(layout: Layout) -> list[Row]:
    """The holes for the parts that are screwed to the panel, from its top left corner."""
    rows: list[Row] = []
    for placed in layout.placed:
        for x, y in holes_of(placed):
            assert isinstance(placed.item, Device) and isinstance(placed.item.part, ScrewedDown)
            slot = placed.item.part.slot
            sizes = [decimal(layout, x), decimal(layout, y)]
            sizes += [decimal(layout, mm) for mm in slot] if slot else ["", ""]
            rows.append((placed.item.tag, placed.item.part_number, *sizes, layout.panel.units))
    return [("tag", "part", "from left", "from top", "slot width", "slot height", "unit"), *rows]


def as_csv(rows: Iterable[Row]) -> str:
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows(rows)
    return out.getvalue()
