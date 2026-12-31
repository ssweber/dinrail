"""What dinrail knows about a part: its size, its place on a rail, and the space that it asks for.

A part gives its sizes in its own unit, inches or `units="mm"`, whatever the unit of the panel. They
are kept in mm. `dinrail.hardware.generic` has the types that a layout file or a shop uses.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from math import isfinite
from numbers import Real
from typing import Literal, Required, TypedDict

from ._looks import LOOKS

INCH = 25.4
UNITS = {"in": INCH, "mm": 1.0}
_2D = "https://cdn.automationdirect.com/static/drawings/2d/{}.pdf"


class LayoutError(ValueError):
    """A value that has no meaning, or a call in a place where it can't be."""


@dataclass(frozen=True)
class Gaps:
    """The free space that a maker recommends around a part. None: the maker says nothing."""

    above: float | None = None
    below: float | None = None
    beside: float | None = None
    beside_heat: float | None = None  # beside a part that gives off heat
    duct: float | None = None
    door: float | None = None  # to the enclosure, the door, or a device in the door
    behind: float | None = None  # behind a device in the door, to what is on the panel
    source: str = ""


@dataclass(frozen=True)
class Needs:
    """The free space without which a part can't be used, on each side of it. None: nothing known.

    This isn't advice, as `Gaps` is. With less, a plug doesn't fit or a door doesn't open. The sides
    are those of the part, so they turn with it on a vertical rail.
    """

    above: float | None = None
    below: float | None = None
    left: float | None = None
    right: float | None = None
    why: str = ""  # what needs the space, such as "its cable plug"
    source: str = ""
    unmeasured: str = ""  # something that needs space, but nobody has the number yet


@dataclass(frozen=True)
class Cover:
    """The plate that closes the open side of a group of terminals. A group has one."""

    part: str
    width: float
    source: str = ""
    what: str = "End cover"


TEXTS = ("why", "source", "unmeasured")  # the fields of `Gaps` and `Needs` that aren't sizes


def number_of(name: str, value: float) -> float:
    if not isinstance(value, Real) or isinstance(value, bool) or not isfinite(value):
        raise LayoutError(f"{name} must be a number, not {value!r}.")
    return float(value)


def _size(name: str, value: float) -> float:
    if (number := number_of(name, value)) < 0:
        raise LayoutError(f"{name} can't be negative, not {value!r}.")
    return number


def _in_mm(part: _Part, sizes: Gaps | Needs) -> dict[str, float]:
    out: dict[str, float] = {}
    for name, value in vars(sizes).items():
        if name not in TEXTS and value is not None:
            out[name] = _size(f"{part}: {name}", value) * part.unit
    return out


class _Part:
    """What every part has. A type sets `what` and `heat` for all of its parts."""

    what: str = "Device"  # what it is, in a few words, for the parts list
    heat: bool = False  # it gives off heat, so a neighbor may ask for more space
    look: str = ""  # one of `_looks.LOOKS`. "" is a plain box.
    ways: int = 1  # poles or ports, for its look

    def __init__(
        self,
        part: str = "",
        *,
        width: float,
        height: float,
        depth: float | None = None,
        units: Literal["in", "mm"] = "in",
        what: str | None = None,
        heat: bool | None = None,
        look: str | None = None,
        gaps: Gaps | None = None,
        source: str = "",
        note: str = "",
    ) -> None:
        if units not in UNITS:
            raise LayoutError(f'units must be "in" or "mm", not {units!r}.')
        self.part, self.units, self.source, self.note = part, units, source, note
        self.unit = UNITS[units]
        for name, size in (("width", width), ("height", height), ("depth", depth)):
            if size is not None and not number_of(f"{self}: {name}", size) > 0:
                raise LayoutError(f"{self}: {name} must be more than 0, not {size!r}.")
        self.width, self.height = width * self.unit, height * self.unit
        self.depth = None if depth is None else depth * self.unit
        if what is not None:
            self.what = what
        if heat is not None:
            self.heat = heat
        if look is not None:
            self.look = look
        if self.look and self.look not in LOOKS:
            names = ", ".join(repr(name) for name in LOOKS)
            raise LayoutError(f'{self}: look must be "" or one of {names}, not {self.look!r}.')
        gaps = gaps or Gaps()
        self.gaps = replace(gaps, **_in_mm(self, gaps))

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.part!r})"


class PartOptions(TypedDict, total=False):
    """What every part takes, for a type that adds an option of its own."""

    width: Required[float]
    height: Required[float]
    depth: float | None
    units: Literal["in", "mm"]
    what: str | None
    heat: bool | None
    look: str | None
    gaps: Gaps | None
    source: str
    note: str


class RailOptions(PartOptions, total=False):
    center: float | None
    locks: str | None
    needs: Needs | None
    cover: Cover | None
    clip: float
    center_from: Literal["", "printed", "worked out", "scaled"]


class PanelOptions(PartOptions, total=False):
    holes: tuple[tuple[float, float], ...] | list[tuple[float, float]]
    hole: float | tuple[float, float] | None


def ways_of(part: _Part, name: str, ways: int) -> int:
    if ways < 1:
        raise LayoutError(f"{part}: {name} must be 1 or more, not {ways!r}.")
    return ways


class OnRail(_Part):
    """A part that clips onto a 35 mm rail.

    `center` is from the top of the part down to the middle of the rail. Without it, dinrail puts the
    rail halfway up the part, and says so on the sheet. `depth` is from the front of the rail to the
    front of the part.
    """

    terminal: bool = False  # a terminal block, which has a spacing of its own
    bracket: bool = False  # an end bracket. No wire goes to it, so it asks for no space.
    locks: str = ""  # modules that lock onto each other share this, and have no gap between them

    def __init__(
        self,
        part: str = "",
        *,
        width: float,
        height: float,
        center: float | None = None,
        depth: float | None = None,
        units: Literal["in", "mm"] = "in",
        what: str | None = None,
        heat: bool | None = None,
        look: str | None = None,
        locks: str | None = None,
        gaps: Gaps | None = None,
        needs: Needs | None = None,
        cover: Cover | None = None,
        socket: str = "",
        clip: float = 0.0,
        center_from: Literal["", "printed", "worked out", "scaled"] = "",
        source: str = "",
        note: str = "",
    ) -> None:
        """`needs` is the space that the part can't be used without. `cover` closes a group of
        terminals. `socket` is the part number of the socket that a relay plugs into: the sizes
        are those of the socket, and `depth` is with the relay in it. `clip` is how far a release clip or a plug reaches past the bottom.
        `center_from` says how `center` is known from the maker's drawing.
        """
        super().__init__(
            part,
            width=width,
            height=height,
            depth=depth,
            units=units,
            what=what,
            heat=heat,
            look=look,
            gaps=gaps,
            source=source,
            note=note,
        )
        if center is not None and not 0 <= number_of(f"{self}: center", center) <= height:
            raise LayoutError(
                f"{self}: center is from the top of the part down to the middle of the rail, so it "
                f"must be from 0 to {height:g}, not {center!r}."
            )
        self.centered = center is None  # nobody said where the rail is
        self.above = self.height / 2 if center is None else center * self.unit
        self.below = self.height - self.above
        if locks is not None:
            self.locks = locks
        needs = needs or Needs()
        self.needs = replace(needs, **_in_mm(self, needs))
        self.cover = (
            replace(cover, width=_size(f"{self}: the width of its cover", cover.width) * self.unit)
            if cover
            else None
        )
        self.socket = socket
        self.clip, self.center_from = _size(f"{self}: clip", clip) * self.unit, center_from


class ScrewedDown(_Part):
    """A part that is screwed to the panel.

    `holes` are the centers of its holes, each from the left and from the top of the part. `hole` is
    the size of one: a diameter, or the width and the height of a slot. `depth` starts at the panel.
    """

    def __init__(
        self,
        part: str = "",
        *,
        width: float,
        height: float,
        depth: float | None = None,
        holes: tuple[tuple[float, float], ...] | list[tuple[float, float]] = (),
        hole: float | tuple[float, float] | None = None,
        units: Literal["in", "mm"] = "in",
        what: str | None = None,
        heat: bool | None = None,
        look: str | None = None,
        gaps: Gaps | None = None,
        source: str = "",
        note: str = "",
    ) -> None:
        super().__init__(
            part,
            width=width,
            height=height,
            depth=depth,
            units=units,
            what=what,
            heat=heat,
            look=look,
            gaps=gaps,
            source=source,
            note=note,
        )
        for x, y in holes:
            if not (0 <= x <= width and 0 <= y <= height):
                raise LayoutError(f"{self}: the hole at {x:g}, {y:g} is not in the part.")
        self.holes = tuple((x * self.unit, y * self.unit) for x, y in holes)
        slot = (hole, hole) if isinstance(hole, int | float) else hole
        self.slot = (slot[0] * self.unit, slot[1] * self.unit) if slot else None


class InDoor(_Part):
    """A part that sits in a cutout of the door.

    `width` and `height` are what you see from the outside. `cutout` is a diameter, or a width and a
    height. `depth` is from the outside of the door to the back of the part, without plugs and wires.
    `body` is the width and the height of what is behind the door, if that isn't the same as in front.
    """

    lock = False  # its latch reaches past the edge of the door, to hold it shut
    with_door = False  # it comes with the enclosure, so there is no hole to cut and nothing to buy

    def __init__(
        self,
        part: str = "",
        *,
        width: float,
        height: float,
        cutout: float | tuple[float, float],
        depth: float | None = None,
        body: tuple[float, float] | None = None,
        units: Literal["in", "mm"] = "in",
        what: str | None = None,
        look: str | None = None,
        gaps: Gaps | None = None,
        source: str = "",
        note: str = "",
    ) -> None:
        super().__init__(
            part,
            width=width,
            height=height,
            depth=depth,
            units=units,
            what=what,
            look=look,
            gaps=gaps,
            source=source,
            note=note,
        )
        self.round = isinstance(cutout, int | float)
        hole = (cutout, cutout) if isinstance(cutout, int | float) else cutout
        behind = body or (max(width, hole[0]), max(height, hole[1]))
        for name, pair in (("cutout", hole), ("body", behind)):
            if len(pair) != 2 or not min(pair) > 0:
                raise LayoutError(f"{self}: {name} must be more than 0, not {pair!r}.")
        self.cutout = (hole[0] * self.unit, hole[1] * self.unit)
        self.body = (behind[0] * self.unit, behind[1] * self.unit)


@dataclass(frozen=True)
class PlateSize:
    """A back panel that a maker sells. Each bolt is `bolt` in from both edges of its corner."""

    part: str
    width: float
    height: float
    bolt: float
    hole: float  # diameter
    source: str


_PLATES = (
    PlateSize(
        "NP2424",
        width=21 * INCH,
        height=21 * INCH,
        bolt=0.88 * INCH,
        hole=0.56 * INCH,
        source=_2D.format("NP2424"),
    ),
    PlateSize(
        "NP2016",
        width=13 * INCH,
        height=17 * INCH,
        bolt=0.88 * INCH,
        hole=0.56 * INCH,
        source=_2D.format("NP2016"),
    ),
)

PLATES: dict[str, PlateSize] = {p.part: p for p in _PLATES}
