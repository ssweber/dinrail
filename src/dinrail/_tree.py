"""Collect a layout from its `with` blocks.

`Subpanel`, `row`, `column` and `dinrail` open a block. Every call inside one adds an item to it, in
order. The result is a plain tree. `_arrange` turns it into positions and `_check` judges them.

Parts keep their own sizes in mm. Every other number is in the panel's unit until it is stored
here, in mm.
"""

from __future__ import annotations

import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from functools import cached_property
from numbers import Integral
from pathlib import Path
from types import TracebackType
from typing import TYPE_CHECKING, Self, TypeVar

from ._parts import INCH, PLATES, UNITS, InDoor, LayoutError, OnRail, ScrewedDown, number_of
from .hardware import END_BRACKET, PARTS

if TYPE_CHECKING:
    from ._door import DoorLayout
    from ._layout import Finding, Layout
    from ._picture import BlockView, Picture, Table
    from ._scene import Scene

AnyLayout = TypeVar("AnyLayout", "Layout", "DoorLayout")
X, Y = 0, 1
MARGIN = {"in": 1.0, "mm": 25.0}
GRID = {"in": 1 / 8, "mm": 1.0}
CUT_SHORT = {"in": 1 / 8, "mm": 3.0}
BESIDE = {"in": 0.5, "mm": 12.0}
RAIL_WIDTH = 35.0
RAIL_BENDS = (4.0, 31.0)  # 27 apart, on the drawing of the DN-R35S1 of AutomationDirect
BOLT_ROOM = 0.5 * INCH  # kept free around the center of a bolt, for its nut

_PACKAGE = str(Path(__file__).parent)


@dataclass(frozen=True)
class Spacing:
    """How a shop spaces its parts, in the panel's unit.

    `duct` is the space above and below a part, up to the duct. `terminals` is the same for terminal
    blocks. `beside` is between a part that is screwed to the panel and the duct next to it, 1/2 in or
    12 mm if you don't give it. With `makers`, a maker's recommendation comes first, and these numbers are for the parts
    that have none. Without it, these numbers win, and dinrail lists the recommendations that they
    go under. The space that a part needs to be used is always kept.
    """

    duct: float
    terminals: float
    makers: bool = True
    beside: float | None = None


SPACINGS = {
    "in": {"normal": Spacing(2, 1.5), "tight": Spacing(1, 1, makers=False)},
    "mm": {"normal": Spacing(50, 40), "tight": Spacing(25, 25, makers=False)},
}


@dataclass(frozen=True)
class Site:
    """The line of the layout file that made an item."""

    file: str
    line: int

    def __str__(self) -> str:
        return f"{self.file}:{self.line}"


def _site() -> Site:
    frame = sys._getframe(1)
    while frame.f_back and frame.f_code.co_filename.startswith(_PACKAGE):
        frame = frame.f_back
    return Site(frame.f_code.co_filename, frame.f_lineno)


@dataclass(eq=False)
class Device:
    """Another tool relies on `tag`, `part_number`, `count` and `site`, here and in `DoorDevice`."""

    tag: str
    part: OnRail | ScrewedDown | None  # None: the part has no known size
    part_number: str  # "" if the layout gives none
    count: int
    site: Site
    label: str = ""  # what it is for, in a few words, for the drawing

    @property
    def bracket(self) -> bool:
        return isinstance(self.part, OnRail) and self.part.bracket

    @property
    def called(self) -> str:
        """What a finding calls it."""
        return self.tag or "An end bracket"


@dataclass(eq=False)
class Duct:
    size: str
    width: float
    height: float
    along: int
    at: float | None
    site: Site


@dataclass(eq=False)
class Spacer:
    size: float
    grow: float
    site: Site


@dataclass(eq=False)
class _Block:
    site: Site

    def __enter__(self) -> Self:
        _stack.append(self)
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        trace: TracebackType | None,
    ) -> None:
        _stack.pop()


@dataclass(eq=False)
class Box(_Block):
    """A row or a column. `along` is the direction in which its items follow each other."""

    along: int
    grow: float = 0
    items: list[Node] = field(default_factory=list)


@dataclass(eq=False)
class Rail(_Block):
    type: str
    height: float
    along: int
    length: float | None
    at: float | None
    spacing: Spacing  # in mm
    brackets: bool
    bracket: OnRail  # which end bracket
    grow: float = 0
    items: list[Device | Spacer] = field(default_factory=list)

    @property
    def devices(self) -> list[Device]:
        return [i for i in self.items if isinstance(i, Device)]

    @property
    def held(self) -> list[Device]:
        """The devices without the end brackets."""
        return [d for d in self.devices if not d.bracket]

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        trace: TracebackType | None,
    ) -> None:
        if kind is None and self.brackets:
            self.items = _with_brackets(self, _panel().margin)
        super().__exit__(kind, error, trace)


Node = Box | Rail | Duct | Device | Spacer
T = TypeVar("T", Box, Rail, Duct, Device, Spacer)

_stack: list[_Block] = []


class Subpanel(_Block):
    """The subpanel of an enclosure. Its items stack from top to bottom.

    Give the part number of a panel that dinrail knows, such as `Subpanel("NP2424")`, or its
    `width` and `height`. `margin` stays free along every edge: 1 in, or 25 mm with `units="mm"`.
    `spacing` is "normal", "tight" or a `Spacing` of your own. On a panel that is too small for it,
    the gaps to the ducts shrink until everything fits, down to 1 in or 25 mm.

    Rails and ducts sit on a `grid` of 1/8 in or 1 mm, so that a tape measure can find them. A gap
    grows to reach it, and never shrinks. A rail or a duct that fits between two things is `cut_short`
    by 1/8 in or 3 mm, and its length is on the grid too. 0 turns either one off.

    dinrail adds an end bracket where there is space: at both ends of a rail, on both sides of a
    spacer, and in a gap that a maker asks for. Between devices that touch, `bracket()` places one by
    hand. `brackets=False` adds none, here or on one rail, and `brackets="DN-EB35"` uses that one in
    place of the KN-EB3.

    `bolts` is how far the bolt in each corner is from both edges, for a panel that dinrail doesn't
    know. `title`, `drawing`, `revision` and `date` are text for the title block, printed as you write
    it, and `notes` are lines of your own for the shop.
    """

    def __init__(
        self,
        part: str | None = None,
        *,
        width: float | None = None,
        height: float | None = None,
        units: str = "in",
        margin: float | None = None,
        spacing: str | Spacing = "normal",
        grid: float | None = None,
        cut_short: float | None = None,
        brackets: bool | str | OnRail = True,
        bolts: float | None = None,
        title: str = "",
        drawing: str = "",
        revision: str = "",
        date: str = "",
        notes: Sequence[str] = (),
    ) -> None:
        super().__init__(_site())
        if _stack:
            raise LayoutError("A Subpanel can't be inside another block.")
        if units not in UNITS:
            raise LayoutError(f'units must be "in" or "mm", not {units!r}.')
        self.units = units
        self.name = part
        self.bolts: list[tuple[float, float]] = []
        self.hole = 0.0
        if part is not None:
            if width is not None or height is not None:
                raise LayoutError("Give a part number or a width and a height, not both.")
            plate = PLATES.get(part)
            if plate is None:
                known = ", ".join(PLATES)
                raise LayoutError(
                    f"dinrail doesn't know the subpanel {part!r}. Give its width and height, "
                    f"or one of these: {known}."
                )
            self.width, self.height, self.hole = plate.width, plate.height, plate.hole
            inset: float | None = plate.bolt
            if bolts is not None:
                raise LayoutError(f"dinrail knows the bolts of {part}, so leave out `bolts`.")
        elif width is None or height is None:
            raise LayoutError("A Subpanel needs a part number, or a width and a height.")
        else:
            self.width = _positive("width", width) * UNITS[units]
            self.height = _positive("height", height) * UNITS[units]
            inset = None if bolts is None else _positive("bolts", bolts) * UNITS[units]
        if inset is not None:
            across, down = (inset, self.width - inset), (inset, self.height - inset)
            self.bolts = [(x, y) for y in down for x in across]
        self.margin = _not_negative("margin", MARGIN[units] if margin is None else margin)
        self.margin *= UNITS[units]
        self.spacing = _spacing(spacing, units)
        self.grid = _not_negative("grid", GRID[units] if grid is None else grid) * UNITS[units]
        short = CUT_SHORT[units] if cut_short is None else cut_short
        self.cut_short = _not_negative("cut_short", short) * UNITS[units]
        self.brackets, self.bracket = _brackets(brackets, END_BRACKET)
        self.title = title
        self.notes = (notes,) if isinstance(notes, str) else tuple(notes)
        self.stated = {"Drawing": drawing, "Revision": revision, "Date": date}
        self.body = Box(self.site, along=Y)

    @property
    def devices(self) -> list[Device]:
        """The devices in the order of the file, for a tool that compares them with a schematic. An
        end bracket is left out, unless you gave it a tag.
        """
        from ._check import devices_of

        return [d for d, _, _ in devices_of(self) if d.tag or not d.bracket]

    def layout(self) -> Layout:
        """Return the position of every item, and the findings."""
        from ._arrange import arrange
        from ._check import check

        layout = arrange(self)
        return replace(layout, findings=check(layout))

    def __call__(self, *, warnings: bool = True) -> Subpanel | BlockView:
        """The panel to show in another tool: in a sheet of ferrule, `show=[panel(warnings=False)]` leaves
        out its warnings and the notes on small gaps. An error is always shown.
        """
        return self if warnings else self._quiet

    @cached_property
    def _quiet(self) -> BlockView:
        from ._picture import BlockView

        return BlockView(lambda: self.picture(warnings=False), self.table.quiet)

    def save(self, path: str | Path, *, tables: bool = True, warnings: bool = True) -> Layout:
        """Write the drawing, print the findings, and return the layout. The end of the name picks the
        format: .svg, .pdf or .dxf. `tables=False` writes only the panel and its dimensions, to put
        in another document. `warnings=False` leaves out the warnings and the notes on small gaps, but
        never an error.
        """
        from ._draw import alone_of, scene_of
        from ._files import write
        from ._picture import left_out

        layout = self.layout()
        shown = _shown(layout, warnings)
        scene, notes = (scene_of(shown), ()) if tables else alone_of(shown)
        write(scene, path, self.units)
        for finding in (*shown.findings, *left_out(notes, self.site)):
            print(finding, file=sys.stderr)
        return layout

    def picture(self, *, warnings: bool = True) -> Picture:
        """Return the panel and its dimensions as finished SVG and PDF, for another tool to place on
        a page of its own, such as ferrule. It writes and prints nothing.
        """
        from ._draw import alone_of
        from ._picture import picture_of

        layout = _shown(self.layout(), warnings)
        scene, notes = alone_of(layout)
        return picture_of(scene, layout.findings, notes, self.site)

    @cached_property
    def table(self) -> Table:
        """The parts, the cut list and the notes as a drawing of its own, for another tool. In a sheet
        of ferrule, `show=[panel, panel.table]` puts it beside the panel.
        """
        from ._draw import table_of
        from ._picture import Table

        def drawn(warnings: bool) -> tuple[Scene, tuple[Finding, ...]]:
            layout = self.layout()
            shown = _shown(layout, warnings)
            # The panel beside it may be the one with the warnings, or the one without.
            return table_of(shown, (layout, _shown(layout, False))), shown.findings

        return Table(drawn, self.site)

    def save_sizes(self, path: str | Path) -> None:
        """Draw the layout on this panel, and beside it on the next two common sizes."""
        from ._draw import sizes_of
        from ._files import write

        write(sizes_of(self.layout()), path, self.units)

    def save_lists(self, path: str | Path) -> None:
        """Write the cut list, the parts and the holes as CSV.

        `save_lists("tumbler")` writes tumbler-cuts.csv, tumbler-parts.csv and tumbler-holes.csv.
        """
        from ._lists import as_csv, cuts, holes, parts

        layout, base = self.layout(), Path(path)
        for name, rows in (("cuts", cuts), ("parts", parts), ("holes", holes)):
            file = base.with_name(f"{base.name}-{name}.csv")
            file.write_text(as_csv(rows(layout)), encoding="utf-8", newline="\n")


@dataclass(eq=False)
class DoorDevice:
    """A device in the door, with the center of its cutout, in mm."""

    tag: str
    part: InDoor
    part_number: str
    site: Site
    label: str
    at: tuple[float, float]
    count: int = 1


class Door(_Block):
    """The door of an enclosure, seen from the outside. Each device has its place, `at=(x, y)`: the
    center of its cutout, from the top left corner.

    With the `panel` behind it and the `depth` from the panel to the closed door, dinrail works out
    how much room is left between them. The panel is centered behind the door.
    """

    def __init__(
        self,
        *,
        width: float,
        height: float,
        panel: Subpanel | None = None,
        depth: float | None = None,
        units: str | None = None,
        title: str = "",
        notes: Sequence[str] = (),
    ) -> None:
        super().__init__(_site())
        if _stack:
            raise LayoutError("A Door can't be inside another block.")
        self.units = units or (panel.units if panel else "in")
        if self.units not in UNITS:
            raise LayoutError(f'units must be "in" or "mm", not {units!r}.')
        if (panel is None) != (depth is None):
            raise LayoutError("Give the panel and the depth from it to the door, or neither.")
        unit = UNITS[self.units]
        self.width = _positive("width", width) * unit
        self.height = _positive("height", height) * unit
        self.panel = panel
        self.depth = None if depth is None else _positive("depth", depth) * unit
        self.title = title
        self.notes = (notes,) if isinstance(notes, str) else tuple(notes)
        self.devices: list[DoorDevice] = []

    def layout(self) -> DoorLayout:
        """Return the place of every device, the room behind it, and the findings."""
        from ._door import arrange_door

        return arrange_door(self)

    def __call__(self, *, warnings: bool = True) -> Door | BlockView:
        """The door to show in another tool: in a sheet of ferrule, `show=[door(warnings=False)]` leaves
        out its warnings and the notes on small gaps. An error is always shown.
        """
        return self if warnings else self._quiet

    @cached_property
    def _quiet(self) -> BlockView:
        from ._picture import BlockView

        return BlockView(lambda: self.picture(warnings=False), self.table.quiet)

    def save(self, path: str | Path, *, tables: bool = True, warnings: bool = True) -> DoorLayout:
        """Write the drawing as .svg, .pdf or .dxf, print the findings, and return the layout.
        `tables=False` writes only the door and its dimensions, to put in another document.
        `warnings=False` leaves out the warnings and the notes on small gaps, but never an error.
        """
        from ._draw_door import scene_of_door
        from ._files import write
        from ._picture import left_out

        layout = self.layout()
        shown = _shown(layout, warnings)
        write(scene_of_door(shown, tables), path, self.units)
        lost = () if tables else left_out(self.notes, self.site)
        for finding in (*shown.findings, *lost):
            print(finding, file=sys.stderr)
        return layout

    def picture(self, *, warnings: bool = True) -> Picture:
        """Return the door and its dimensions as finished SVG and PDF, for another tool to place on
        a page of its own, such as ferrule. It writes and prints nothing.
        """
        from ._draw_door import alone_of_door
        from ._picture import picture_of

        layout = _shown(self.layout(), warnings)
        scene = alone_of_door(layout)
        return picture_of(scene, layout.findings, self.notes, self.site)

    @cached_property
    def table(self) -> Table:
        """The cutouts, the parts and the notes as a drawing of its own, for another tool. In a sheet
        of ferrule, `show=[door, door.table]` puts it beside the door.
        """
        from ._draw_door import table_of_door
        from ._picture import Table

        def drawn(warnings: bool) -> tuple[Scene, tuple[Finding, ...]]:
            layout = _shown(self.layout(), warnings)
            return table_of_door(layout), layout.findings

        return Table(drawn, self.site)

    def save_lists(self, path: str | Path) -> None:
        """Write the cutouts and the parts as CSV: `save_lists("door")` writes door-cutouts.csv and
        door-parts.csv.
        """
        from ._door import cutouts, door_parts
        from ._lists import as_csv

        base = Path(path)
        for name, rows in (("cutouts", cutouts(self)), ("parts", door_parts(self))):
            file = base.with_name(f"{base.name}-{name}.csv")
            file.write_text(as_csv(rows), encoding="utf-8", newline="\n")


def row(*, grow: float = 0) -> Box:
    """Place the items inside from left to right."""
    return _add(Box(_site(), along=X, grow=_not_negative("grow", grow)))


def column(*, grow: float = 0) -> Box:
    """Place the items inside from top to bottom."""
    return _add(Box(_site(), along=Y, grow=_not_negative("grow", grow)))


def dinrail(
    type: str = "35x7.5",
    *,
    length: float | None = None,
    vertical: bool = False,
    at: float | None = None,
    spacing: str | Spacing | None = None,
    brackets: bool | str | OnRail | None = None,
    grow: float = 0,
) -> Rail:
    """A DIN rail, with the devices inside clipped onto it.

    `type` is the rail's width and height in mm. Without a `length`, the rail fills the space that it
    has. `at` pins its centerline, from the top of the panel, or from the left if it is `vertical`.
    `spacing` and `brackets` are for this rail only, in place of the panel's. `grow` adds room above
    and below it.

    Devices start at the left, or at the top if the rail is `vertical`. A `spacer()` takes the free
    space, so what comes after it goes to the other end.
    """
    width, height = _size("A rail", type, "35x7.5")
    if width != RAIL_WIDTH:
        raise LayoutError(f"dinrail only knows rail that is 35 mm wide, not {type!r}.")
    panel = _panel()
    unit = UNITS[panel.units]
    held, which = _brackets(panel.brackets if brackets is None else brackets, panel.bracket)
    return _add(
        Rail(
            _site(),
            type=type,
            height=height,
            along=Y if vertical else X,
            length=None if length is None else _positive("length", length) * unit,
            at=None if at is None else _not_negative("at", at) * unit,
            spacing=panel.spacing if spacing is None else _spacing(spacing, panel.units),
            brackets=held,
            bracket=which,
            grow=_not_negative("grow", grow),
        )
    )


def duct(size: str, *, at: float | None = None) -> None:
    """Wire duct, by width and height in the panel's unit, such as `duct("1.5x3")`.

    It runs down in a row, and across everywhere else. `at` pins its centerline, from the top of the
    panel, or from the left if it runs down.
    """
    width, height = _size("A duct", size, "1.5x3")
    unit = UNITS[_panel().units]
    along = X if _items_along(_stack[-1]) == Y else Y
    pin = None if at is None else _not_negative("at", at) * unit
    _add(Duct(size, width * unit, height * unit, along, pin, _site()))


def device(
    tag: str,
    *,
    part: str | OnRail | ScrewedDown | InDoor | None = None,
    count: int = 1,
    label: str = "",
    at: tuple[float, float] | None = None,
) -> None:
    """A device by its tag. It clips onto the rail that it is in. Outside a rail, it is screwed to
    the panel. `count` is for parts that stand side by side under one tag, such as terminals.
    `label` says what it is for, such as "Motion controller", and is drawn with the tag.

    In a `Door`, `at` is the center of its cutout, from the left and from the top of the door.
    """
    if not isinstance(count, Integral) or count < 1:
        raise LayoutError(f"count must be a whole number, 1 or more, not {count!r}.")
    if part is not None and not isinstance(part, str | OnRail | ScrewedDown | InDoor):
        raise LayoutError(
            f"part must be a part number or a part such as Relay(width=1, height=3), not {part!r}."
        )
    known = PARTS.get(part) if isinstance(part, str) else part
    name = part if isinstance(part, str) else part.part if part else ""
    door = _stack[0] if _stack else None
    if isinstance(door, Door):
        if not isinstance(known, InDoor):
            why = "goes on the panel" if known else "has no size that dinrail knows"
            raise LayoutError(f"{tag} {why}. A door takes parts such as Hmi and PushButton.")
        if count != 1:
            raise LayoutError(f"{tag}: in a door, each device has a tag and a place of its own.")
        if isinstance(at, str | dict | set) or not hasattr(at, "__len__") or len(at) != 2:
            raise LayoutError(f"{tag} needs a place in the door, such as at=(12, 6).")
        unit = UNITS[door.units]
        spot = (_not_negative("at", at[0]) * unit, _not_negative("at", at[1]) * unit)
        door.devices.append(DoorDevice(tag, known, name, _site(), label, spot))
        return
    if isinstance(known, InDoor):
        raise LayoutError(f"{tag} goes in a door. Put it inside `with Door(...):`.")
    if at is not None:
        raise LayoutError(f"{tag}: at= is for a device in a door. On a panel, the order decides.")
    _add(Device(tag, known, name, int(count), _site(), label))


def bracket() -> None:
    """An end bracket on a rail. Use it to hold a device, or as a small space between two of them.

    dinrail adds one only where there is space, and leaves the places alone where you have put your
    own. Between devices that touch, it adds none.
    """
    _panel()
    rail = _stack[-1]
    if not isinstance(rail, Rail):
        raise LayoutError("A bracket clips onto a rail. Put it inside `with dinrail():`.")
    _add(_end_bracket(rail.bracket, _site()))


def _brackets(value: bool | str | OnRail, usual: str | OnRail) -> tuple[bool, OnRail]:
    """If dinrail adds end brackets, and which one."""
    name = usual if isinstance(value, bool) else value
    part = PARTS.get(name) if isinstance(name, str) else name
    if not isinstance(part, OnRail) or not part.bracket:
        raise LayoutError(f"brackets must be True, False or an end bracket, not {value!r}.")
    return bool(value), part


def _end_bracket(part: OnRail, site: Site) -> Device:
    return Device("", part, part.part, 1, site)


def _with_brackets(rail: Rail, margin: float) -> list[Device | Spacer]:
    """Put end brackets where devices could slide: at the ends of the rail, beside a spacer, and in
    a gap that a maker asks for. Devices that touch have none between them, and none stands in the
    space that a part can't do without.
    """
    from ._gaps import Face, GapRules, needs_of, width_of

    rules, items, spacing = GapRules(margin), rail.items, rail.spacing
    out: list[Device | Spacer] = []
    last: Device | None = None
    between: list[Device | Spacer] = []  # spacers and your own brackets, since the last device

    def is_bracket(item: Device | Spacer) -> bool:
        return isinstance(item, Device) and item.bracket

    def held(after: Device | None, before: Device | None) -> list[Device | Spacer]:
        """What is between two devices, with the brackets that it needs."""
        site = (before or after or items[0]).site
        after_it = after and not needs_of(after.part).right
        before_it = before and not needs_of(before.part).left
        if after and before and not any(isinstance(i, Spacer) for i in between):
            if between:
                return between
            here = Face(after.part, "right", spacing)
            gap = rules.between(before.part, "left", spacing, (here,))
            one = _end_bracket(rail.bracket, site)
            if not after_it or not before_it:
                return [one] if gap and (after_it or before_it) else []
            if gap > width_of(one):
                return [one, _end_bracket(rail.bracket, site)]
            return [one] if gap else []
        first = after_it and not (between and is_bracket(between[0]))
        final = before_it and not (between and is_bracket(between[-1]))
        return [
            *([_end_bracket(rail.bracket, site)] if first else []),
            *between,
            *([_end_bracket(rail.bracket, site)] if final else []),
        ]

    for item in items:
        if isinstance(item, Device) and not item.bracket:
            out += [*held(last, item), item]
            last, between = item, []
        else:
            between.append(item)
    return [*out, *(held(last, None) if last else between)]


def spacer(size: float | None = None, *, grow: float | None = None) -> None:
    """Free space. Without a size, it takes a share of the space that is left."""
    unit = UNITS[_panel().units]
    share = (1 if size is None else 0) if grow is None else _not_negative("grow", grow)
    fixed = 0 if size is None else _not_negative("size", size) * unit
    _add(Spacer(fixed, share, _site()))


def _spacing(value: str | Spacing, units: str) -> Spacing:
    """The spacing by its name or as it is, in mm."""
    if isinstance(value, str):
        named = SPACINGS[units].get(value)
        if named is None:
            raise LayoutError(f'spacing must be "normal", "tight" or a Spacing, not {value!r}.')
        value = named
    unit = UNITS[units]
    return Spacing(
        _not_negative("duct", value.duct) * unit,
        _not_negative("terminals", value.terminals) * unit,
        value.makers,
        _not_negative("beside", BESIDE[units] if value.beside is None else value.beside) * unit,
    )


def _panel() -> Subpanel:
    if not _stack or not isinstance(_stack[0], Subpanel):
        raise LayoutError("This call belongs inside a `with Subpanel(...):` block.")
    return _stack[0]


def _items_along(block: _Block) -> int:
    return block.along if isinstance(block, Box | Rail) else Y


def _add(node: T) -> T:
    _panel()
    block = _stack[-1]
    if isinstance(block, Rail):
        if not isinstance(node, Device | Spacer):
            raise LayoutError("A rail holds only devices and spacers.")
        block.items.append(node)
    elif isinstance(block, Subpanel):
        block.body.items.append(node)
    elif isinstance(block, Box):
        block.items.append(node)
    return node


def _size(what: str, text: str, example: str) -> tuple[float, float]:
    match = re.fullmatch(r"\s*(\d*\.?\d+)\s*x\s*(\d*\.?\d+)\s*", text)
    if not match or not all(float(n) for n in match.groups()):
        raise LayoutError(f'{what} needs a width and a height, such as "{example}", not {text!r}.')
    return float(match[1]), float(match[2])


def _shown(layout: AnyLayout, warnings: bool) -> AnyLayout:
    """The layout with the findings to show. Without `warnings`, those are the errors, and the notes
    that aren't about small gaps.
    """
    if warnings:
        return layout
    kept = tuple(f for f in layout.findings if f.level != "warning" and not f.small)
    return replace(layout, findings=kept)


def _positive(name: str, value: float) -> float:
    if (number := number_of(name, value)) <= 0:
        raise LayoutError(f"{name} must be more than 0, not {value!r}.")
    return number


def _not_negative(name: str, value: float) -> float:
    if (number := number_of(name, value)) < 0:
        raise LayoutError(f"{name} can't be negative, not {value!r}.")
    return number
