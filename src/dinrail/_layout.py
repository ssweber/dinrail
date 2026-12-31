"""A layout with its positions, as plain data in mm from the panel's top left corner.

`_arrange` fills it in, `_check` adds the findings, and the drawing and the lists read it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from ._tree import Device, DoorDevice, Duct, Rail, Site, Spacing, Subpanel, X

Item = Duct | Rail | Device
Side = Literal["above", "below", "left", "right"]
Level = Literal["error", "warning", "info"]

NEAR = 0.1  # less than anyone can measure on a panel, and more than makers lose by rounding
_SIDES: tuple[Side, ...] = ("above", "below", "left", "right")
_FLAT = ("above", "below", "to the left of", "to the right of")
_TURNED = ("to the right of", "to the left of", "above", "below")


@dataclass(frozen=True)
class Placed:
    """An item at its position. `line` is the centerline of a rail: y, or x if it is vertical."""

    item: Item
    x: float
    y: float
    width: float
    height: float
    line: float | None = None
    vertical: bool = False
    shortened: bool = False  # a duct that stops short of a bolt


@dataclass(frozen=True)
class Clearance:
    """The free space on one side of a device, next to what it should be."""

    rail: Rail | None  # None for a part that is screwed to the panel
    device: Device
    side: Side  # of the part, so it turns with the part on a vertical rail
    free: float  # less than 0 if the device reaches into its neighbor
    need: float  # the part can't be used with less
    asked: float  # by the spacing, and no more than there is room for
    full: float  # by the spacing, on a panel that is large enough
    maker: float  # what the maker recommends, or 0
    spacing: Spacing  # what `asked` goes by
    other_maker: float = 0.0  # what the maker of the neighbor recommends
    outside: float = 0.0  # the margin of the panel, which is free too, if nothing else is there

    @property
    def whose(self) -> Literal["its maker", "its neighbor's maker", "the shop"]:
        """Who asks for `asked`."""
        if self.spacing.makers and self.maker > self.asked - 1e-6:
            return "its maker"
        return "its neighbor's maker" if self.other_maker > self.asked - 1e-6 else "the shop"

    @property
    def where(self) -> str:
        """Which side of the device this is on the panel. A vertical rail turns it clockwise."""
        return (_TURNED if self.rail and self.rail.along != X else _FLAT)[_SIDES.index(self.side)]


@dataclass(frozen=True)
class Finding:
    """Something to tell the user. `items` and `clearances` say what it is about, if anything."""

    level: Level
    text: str
    site: Site
    items: tuple[Item | DoorDevice, ...] = ()
    clearances: tuple[Clearance, ...] = ()
    small: bool = False  # a note that only says which gaps are small

    @property
    def where(self) -> str:
        """The line of the layout file, as "file:line"."""
        return str(self.site)

    def __str__(self) -> str:
        return f"{self.site}: {self.level}: {self.text}"


@dataclass(frozen=True)
class Layout:
    panel: Subpanel
    placed: tuple[Placed, ...]
    clearances: tuple[Clearance, ...] = ()
    over: tuple[float, float] = (0.0, 0.0)  # how much wider and higher the panel should be
    crowded: tuple[tuple[Rail, float], ...] = ()  # too short, and the length that the devices need
    clashes: tuple[
        tuple[Rail | Duct, float], ...
    ] = ()  # pinned over what is before it, by how much
    tallest: tuple[float, Device] | None = None  # the row to blame if the panel is too low
    findings: tuple[Finding, ...] = ()
    most: tuple[float | None, float | None] = (None, None)  # the largest gap to a duct that fits

    @property
    def shrunk(self) -> bool:
        """Whether gaps are smaller than the spacing says, so that it all fits."""
        return self.most != (None, None)
