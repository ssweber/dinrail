"""How far a part reaches, and how much space it asks for.

A gap comes from three places: what the maker recommends (`Gaps`), what the shop likes (`Spacing`),
and what the part can't do without (`Needs`). The spacing says which of the first two counts. The
third always does. Between two items, the larger of what they ask for counts.

On a panel that is too small for all that, no gap to a duct is larger than `most`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from ._layout import Side
from ._parts import INCH, Gaps, Needs, OnRail, ScrewedDown
from ._tree import Device, Rail, Spacing, X

Part = OnRail | ScrewedDown | None

ENDS: tuple[Side, Side] = ("left", "right")
UPRIGHT: tuple[Side, Side] = ("above", "below")
UNKNOWN = 1 * INCH  # stands in for each size of a part that has none: drawn, and an error


@dataclass(frozen=True)
class Face:
    """The side that a device turns to its neighbor."""

    part: Part
    side: Side
    spacing: Spacing


Neighbor = Literal["duct", "edge"] | Face
Neighbors = tuple[Neighbor, ...]


# ---- Sizes ----


def reach(part: Part, side: Side) -> float:
    """How far a part on a rail reaches from the centerline."""
    if part is None:
        return UNKNOWN
    if isinstance(part, ScrewedDown):
        return part.height / 2
    return part.above if side == "above" else part.below


def width_of(device: Device) -> float:
    part = device.part
    cover = part.cover.width if isinstance(part, OnRail) and part.cover else 0.0
    return (part.width if part else UNKNOWN) * device.count + cover


def height_of(device: Device) -> float:
    return device.part.height if device.part else 2 * UNKNOWN


def gaps_of(part: Part) -> Gaps:
    return part.gaps if part else Gaps()


def locked(part: Part, other: Neighbor) -> bool:
    """Modules that lock onto each other, such as a PLC and its cards."""
    if not isinstance(part, OnRail) or not isinstance(other, Face):
        return False
    return bool(part.locks) and part.locks == getattr(other.part, "locks", "")


def needs_of(part: Part) -> Needs:
    return part.needs if isinstance(part, OnRail) else Needs()


def shop_gap(part: Part, spacing: Spacing) -> float:
    """The space that the shop keeps above and below a part."""
    if isinstance(part, OnRail) and part.bracket:
        return 0.0
    terminal = isinstance(part, OnRail) and part.terminal
    return spacing.terminals if terminal else spacing.duct


def shop_beside(part: Part, spacing: Spacing, other: Neighbor) -> float:
    """The space that the shop keeps beside a part: for a screwdriver, between a part that is
    screwed to the panel and a duct.
    """
    return (spacing.beside or 0.0) if isinstance(part, ScrewedDown) and other == "duct" else 0.0


def no_makers_gap(part: Part) -> bool:
    gaps = gaps_of(part)
    if part is None or (isinstance(part, OnRail) and part.bracket):
        return False
    return gaps.above is None and gaps.below is None and gaps.duct is None


def sides_across(rail: Rail) -> tuple[Side, Side]:
    """The sides of the devices that face the start and the end of the axis across the rail."""
    return ("above", "below") if rail.along == X else ("below", "above")


def _biggest(*values: float | None) -> float | None:
    return max((v for v in values if v is not None), default=None)


# ---- Rules ----


@dataclass(frozen=True)
class GapRules:
    """What a part asks for on one side of it, by what is there. `margin` is that of the panel, and
    `most` is the largest gap to a duct that there is room for.
    """

    margin: float
    most: float | None = None

    def maker(self, part: Part, side: Side, other: Neighbor) -> float | None:
        """The gap that a part's maker recommends to a neighbor on one side of it."""
        gaps = gaps_of(part)
        own = {"above": gaps.above, "below": gaps.below}.get(side, gaps.beside)
        if other == "edge":
            # The makers mean the wall of the enclosure, which is no closer than the panel's edge.
            wall = _biggest(own, gaps.door)
            return None if wall is None else max(0.0, wall - self.margin)
        if other == "duct":
            return _biggest(own if side in ("above", "below") else None, gaps.duct) or own
        hot = isinstance(other, Face) and other.part is not None and other.part.heat
        return _biggest(own, gaps.beside_heat if hot else None)

    def need(self, part: Part, side: Side, other: Neighbor) -> float:
        """The space that a part can't do without on one side of it."""
        need = getattr(needs_of(part), side) or 0.0
        return max(0.0, need - self.margin) if other == "edge" else need

    def asked_by(self, part: Part, side: Side, spacing: Spacing, other: Neighbor) -> float:
        """The gap that a part asks for on one side of it, no larger than there is room for."""
        full = self.recommended(part, side, spacing, other)
        if self.most is None or not (other == "duct" or side not in ENDS):
            return full
        return max(min(full, self.most), self.heat(part, other), self.need(part, side, other))

    def heat(self, part: Part, other: Neighbor) -> float:
        """The distance that a part keeps from a hot neighbor, on any panel."""
        hot = isinstance(other, Face) and other.part is not None and other.part.heat
        return (gaps_of(part).beside_heat or 0.0) if hot else 0.0

    def recommended(self, part: Part, side: Side, spacing: Spacing, other: Neighbor) -> float:
        """The gap that a part asks for on one side of it, by the spacing."""
        if locked(part, other) and side in ENDS:
            return 0.0
        maker, need = self.maker(part, side, other), self.need(part, side, other)
        if side in ENDS:
            shop = shop_beside(part, spacing, other)
        else:
            shop = 0.0 if other == "edge" else shop_gap(part, spacing)
        if maker is None:
            return max(shop, need)
        if spacing.makers:
            return max(maker, need)
        if other == "duct" or side not in ENDS:
            maker = max(self.heat(part, other), min(maker, shop_gap(part, spacing)))
        return max(maker, need)

    def between(self, part: Part, side: Side, spacing: Spacing, others: Neighbors) -> float:
        """The larger of what a part and each of its neighbors ask for."""
        asked = [0.0]
        for other in others:
            asked.append(self.asked_by(part, side, spacing, other))
            if isinstance(other, Face):
                here = Face(part, side, spacing)
                asked.append(self.asked_by(other.part, other.side, other.spacing, here))
        return max(asked)
