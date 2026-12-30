"""What the shop cuts, buys and drills, as rows for CSV files."""

from __future__ import annotations

import csv
import io
from collections import Counter
from collections.abc import Iterable
from fractions import Fraction
from math import floor

from ._arrange import NEAR, Layout, Placed
from ._parts import PanelPart
from ._tree import UNITS, Device, Duct, Rail

Row = tuple[str | int, ...]


def cut_of(layout: Layout, placed: Placed) -> float:
    """The length to cut. A rail or a duct that ends against something is cut short, to drop in."""
    axis = int(placed.vertical)
    start, size = _span(placed, axis)
    if isinstance(placed.item, Rail) and placed.item.length is not None:
        return size
    panel = layout.panel
    if any(_ends_at(placed, other, axis) for other in layout.placed):
        size -= panel.cut_short
    return floor((size + NEAR) / panel.grid) * panel.grid if panel.grid else size


def _span(placed: Placed, axis: int) -> tuple[float, float]:
    return (placed.y, placed.height) if axis else (placed.x, placed.width)


def _ends_at(placed: Placed, other: Placed, axis: int) -> bool:
    """Whether an end of an item is against another item."""
    (a, along), (b, other_along) = _span(placed, axis), _span(other, axis)
    (c, across), (d, other_across) = _span(placed, 1 - axis), _span(other, 1 - axis)
    beside = min(c + across, d + other_across) - max(c, d) > NEAR
    return beside and (abs(b + other_along - a) < NEAR or abs(a + along - b) < NEAR)


def number(layout: Layout, mm: float) -> str:
    """A size in the panel's unit, as the drawing prints it: 8 1/4 if a tape measure shows it."""
    if layout.panel.units == "mm":
        return f"{mm:.1f}".removesuffix(".0")
    inches = mm / UNITS["in"]
    steps = round(inches * 16)
    if abs(inches - steps / 16) > 0.01:
        return f"{inches:.2f}"
    whole, rest = divmod(Fraction(steps, 16), 1)
    return " ".join(str(n) for n in (whole, rest) if n) or "0"


def decimal(layout: Layout, mm: float) -> str:
    """A size in the panel's unit, as the lists print it, for a spreadsheet."""
    return f"{mm / UNITS[layout.panel.units]:.3f}".rstrip("0").rstrip(".")


def holes_of(placed: Placed) -> list[tuple[float, float]]:
    """The centers of the slots of a part that is screwed to the panel."""
    part = placed.item.part if isinstance(placed.item, Device) else None
    if not isinstance(part, PanelPart):
        return []
    x, y = placed.x + placed.width / 2, placed.y + placed.height / 2
    across, down = part.holes
    return [(x + i * across / 2, y + j * down / 2) for j in (-1, 1) for i in (-1, 1)]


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
    """Each part number, with how many there are and their tags."""
    tags: dict[str, list[str]] = {}
    count: Counter[str] = Counter()
    for placed in layout.placed:
        if isinstance(placed.item, Device):
            tags.setdefault(placed.item.name, []).append(placed.item.tag)
            count[placed.item.name] += placed.item.count
    rows: list[Row] = [(name, count[name], " ".join(tags[name])) for name in sorted(tags)]
    if layout.panel.name:
        rows.insert(0, (layout.panel.name, 1, "back panel"))
    return [("part", "count", "tags"), *rows]


def holes(layout: Layout) -> list[Row]:
    """The holes for the parts that are screwed to the panel, from its top left corner."""
    rows: list[Row] = []
    for placed in layout.placed:
        for x, y in holes_of(placed):
            assert isinstance(placed.item, Device) and isinstance(placed.item.part, PanelPart)
            wide, high = placed.item.part.slot
            sizes = [decimal(layout, mm) for mm in (x, y, wide, high)]
            rows.append((placed.item.tag, placed.item.name, *sizes, layout.panel.units))
    return [("tag", "part", "from left", "from top", "slot width", "slot height", "unit"), *rows]


def as_csv(rows: Iterable[Row]) -> str:
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows(rows)
    return out.getvalue()
