"""The sizes that people commonly buy, to show a layout on the next ones up."""

from __future__ import annotations

from collections.abc import Iterator
from copy import copy
from dataclasses import dataclass, replace

from ._arrange import arrange
from ._layout import NEAR, Layout
from ._tree import UNITS, BackPanel

# Height x width of the enclosure. In inches, these are the wall-mount ones with one door that
# AutomationDirect has the most of in stock (2026-12-30), and the larger ones of its table. Its
# panels are 3 in smaller both ways: https://cdn.automationdirect.com/static/specs/encsubpanelsnp.pdf
# In mm, they are from Chint's NXW5 catalog, page 4, which doesn't give the size of the panel. On
# Rittal's AX it is 55 mm narrower and 25 mm lower, such as 545 x 975 in the AX 1090.000 of
# 600 x 1000: https://www.rittal.com/pdf-creator/variant/us-en/1090000
_COMMON = {
    "in": "12x12 16x12 16x16 20x16 20x20 24x16 24x20 24x24 30x20 30x24 30x30 36x24 36x30 36x36 "
    "42x30 42x36 48x36 60x36 72x36",
    "mm": "300x300 400x300 400x400 500x400 500x500 600x400 600x500 600x600 700x500 800x600 800x800 "
    "1000x600 1000x800 1000x1000 1200x800 1200x1000",
}
_SMALLER = {"in": (3, 3), "mm": (25, 55)}  # the panel than its enclosure: in height, in width


@dataclass(frozen=True)
class Common:
    """An enclosure of a common size and its back panel, in mm."""

    box_height: float
    box_width: float
    height: float
    width: float


def common(units: str, turned: bool = False) -> list[Common]:
    """The common sizes, from small to large, on their side if `turned`."""
    unit, (lower, narrower) = UNITS[units], _SMALLER[units]
    sizes = []
    for size in _COMMON[units].split():
        high, wide = (int(n) for n in size.split("x"))
        if turned:
            high, wide = wide, high
        inside = ((high - lower) * unit, (wide - narrower) * unit)
        sizes.append(Common(high * unit, wide * unit, *inside))
    return sorted(set(sizes), key=lambda s: s.height * s.width)


def larger(panel: BackPanel, count: int = 2) -> Iterator[tuple[Common, Layout]]:
    """The layout on the next common sizes that it fits on, each larger both ways than the one
    before. They are on their side if the panel is.
    """
    last: Common | None = None
    for size in common(panel.units, turned=panel.width > panel.height):
        more = size.width - panel.width, size.height - panel.height
        if min(more) < -NEAR or max(more) < NEAR:
            continue
        if last and (size.width <= last.width or size.height <= last.height):
            continue
        layout = on(panel, size)
        if not any(layout.over):
            yield size, layout
            last, count = size, count - 1
        if not count:
            return


def on(panel: BackPanel, size: Common) -> Layout:
    """The same layout on another panel, whose bolts nobody knows."""
    other = copy(panel)
    other.name, other.width, other.height = None, size.width, size.height
    other.bolts, other.hole = [], 0.0
    return replace(arrange(other), findings=())
