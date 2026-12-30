"""What the shop cuts, buys and drills, as rows for CSV files."""

from __future__ import annotations

import csv
import io
from collections import Counter
from collections.abc import Iterable

from ._arrange import Layout, Placed
from ._parts import PanelPart
from ._tree import UNITS, Device, Duct, Rail

Row = tuple[str | int, ...]


def length_of(placed: Placed) -> float:
    return placed.height if placed.vertical else placed.width


def number(layout: Layout, mm: float) -> str:
    """A size in the panel's unit, as the drawing and the lists print it."""
    places = 2 if layout.panel.units == "in" else 1
    return f"{mm / UNITS[layout.panel.units]:.{places}f}"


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
            count["duct", placed.item.size, number(layout, length_of(placed))] += 1
        elif isinstance(placed.item, Rail):
            count["rail", placed.item.type, number(layout, length_of(placed))] += 1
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
            sizes = [number(layout, mm) for mm in (x, y, wide, high)]
            rows.append((placed.item.tag, placed.item.name, *sizes, layout.panel.units))
    return [("tag", "part", "from left", "from top", "slot width", "slot height", "unit"), *rows]


def as_csv(rows: Iterable[Row]) -> str:
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows(rows)
    return out.getvalue()
