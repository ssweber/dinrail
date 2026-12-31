"""Draw a door as a sheet of plain shapes, full size, seen from the outside.

The numbers at the top and at the left go to the centers of the cutouts. What is on the panel behind
the door is in light gray.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import partial

from ._check import show
from ._door import DoorLayout, body, door_parts, front, name_of
from ._layout import NEAR
from ._lists import Row, on_tape
from ._looks import LOOKS, moved
from ._paper import BIG, MID, SMALL, Paper, fitted, long, spread, stepped, wrap
from ._scene import Circle, Line, Rect, Scene, Shape, Text
from ._tree import Device, DoorDevice


def scene_of_door(layout: DoorLayout, tables: bool = True) -> Scene:
    """The whole sheet, or without `tables` only the door and its dimensions."""
    return _DoorSheet(layout).draw(tables)


def alone_of_door(layout: DoorLayout, text: float | None = None) -> Scene:
    """The door and its dimensions, with texts of up to `text` mm."""
    return fitted(partial(_DoorSheet, layout), text)[1]


def table_of_door(layout: DoorLayout, text: float | None = None) -> Scene:
    """What the sheet has beside the door, with texts of the same size as on the door."""
    sheet, _ = fitted(partial(_DoorSheet, layout), text)
    sheet.out.clear()
    sheet.tables(0.0, 0.0)
    return sheet.alone()


@dataclass
class _DoorSheet(Paper):
    layout: DoorLayout
    text: float | None = None  # the size of the largest text in mm, or None to suit the door
    out: list[Shape] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.door = self.layout.door
        self.em = self.text or max(6.0, max(self.door.width, self.door.height) / 62)
        self.errors = [f for f in self.layout.findings if f.level == "error"]
        self.warnings = [f for f in self.layout.findings if f.level == "warning"]
        self.wrong = {item for f in self.errors for item in f.items}

    def size(self, mm: float) -> str:
        return on_tape(self.door.units, mm)

    def own_notes(self) -> list[str]:
        return list(self.door.notes)

    def draw(self, tables: bool) -> Scene:
        em, door = self.em, self.door
        self.behind()
        above, before = (self.numbers(axis) for axis in (0, 1))
        for device in door.devices:
            self.device(device)
        for device in door.devices:
            self.name(device)
        self.out.append(Rect("panel", 0, 0, door.width, door.height))
        self.overall()
        left, top = -before - 2 * em, -above - 2 * em
        if tables:
            column = door.width + 6 * em
            wide, low = self.column(column)
            right, low = column + wide, max(low, door.height + 5 * em)
        else:
            self.view_title(door.title or "Door", door.height + 5 * em, door.width)
            right, low = self.extent()
        for level, found, words in (
            ("error", self.errors, "DO NOT CUT."),
            ("warning", self.warnings, "CHECK WITH THE DESIGNER FIRST."),
        ):
            if count := len(found):
                listed = ", listed at the right" if tables else ""
                text = f"{words} {count} {level}{'s' * (count > 1)}{listed}."
                top = self.banner(f"{level}-banner", text, left, right, top)
                break
        width, height = right + em - left + em, low - top + em
        paper = Rect("paper", left - em, top, width, height)
        return Scene(left - em, top, width, height, (paper, *self.out), em)

    def behind(self) -> None:
        """What is on the panel, under everything else."""
        for p in self.layout.panel:
            if isinstance(p.item, Device) and p.item.bracket:
                continue
            self.out.append(Rect("behind", p.x, p.y, p.width, p.height))
            if isinstance(p.item, Device):
                flat = p.width > 0.6 * p.height
                room = (p.width if flat else p.height) / long(p.item.tag, bold=True)
                most = min(SMALL * self.em, 0.9 * room, 0.8 * (p.height if flat else p.width))
                size = stepped(most, self.em)
                x, y = p.x + p.width / 2, p.y + p.height / 2
                self.out.append(Text("behind-tag", x, y, p.item.tag, size, turned=not flat))

        for device in self.door.devices:
            if device.part.lock:  # where its latch turns, as far as that is on the door
                left, top, right, bottom = body(device)
                x, y = max(left, 0.0), max(top, 0.0)
                wide, high = min(right, self.door.width) - x, min(bottom, self.door.height) - y
                if wide > 0 and high > 0:
                    self.out.append(Rect("latch", x, y, wide, high))

    def device(self, device: DoorDevice) -> None:
        part, (x, y) = device.part, device.at
        left, top, right, bottom = front(device)
        mark = "error" if device in self.wrong else ""
        if part.round:
            self.out.append(Circle("device", x, y, part.width / 2))
        else:
            self.out.append(Rect("device", left, top, right - left, bottom - top, mark=mark))
        if part.look:
            shapes = LOOKS[part.look](part.width, part.height, part.ways)
            self.out += [moved(shape, left, top) for shape in shapes]
        if part.round and mark:
            self.out.append(Rect("outline", left, top, right - left, bottom - top, mark=mark))
        if part.with_door:
            return
        wide, high = part.cutout
        if part.round:
            self.out.append(Circle("cutout", x, y, wide / 2))
        else:
            self.out.append(Rect("cutout", x - wide / 2, y - high / 2, wide, high))
        n = 0.5 * self.em
        self.out.append(Line("cutout-center", ((x - n, y), (x + n, y))))
        self.out.append(Line("cutout-center", ((x, y - n), (x, y + n))))

    def name(self, device: DoorDevice) -> None:
        """The tag and the label below the device, where they hide none of it."""
        em, x = self.em, device.at[0]
        y = front(device)[3] + em
        self.out.append(Text("tag", x, y, device.tag, BIG * em, halo=True))
        if device.label:
            room = max(device.part.width, 6 * em)
            for i, line in enumerate(wrap(device.label, room / (SMALL * em))):
                at = y + (1.05 + 0.85 * i) * em
                self.out.append(Text("detail", x, at, line, SMALL * em, halo=True))

    def numbers(self, axis: int) -> float:
        """The numbers of the centers, at the top (0) or at the left (1). Return how far they reach."""
        em = self.em
        found: dict[float, float] = {}  # each center, and the farthest device that has it
        for device in self.door.devices:
            if device.part.with_door:
                continue
            at = round(device.at[axis], 3)
            found[at] = max(found.get(at, 0.0), device.at[1 - axis])
        if not found:
            return 0.0

        def spot(along: float, out: float) -> tuple[float, float]:
            return (along, out) if axis == 0 else (out, along)

        jog = 1.6 * em
        for at, place, _ in spread(((at, "") for at in found), 1.5 * em):
            points = (spot(at, found[at]), spot(at, -jog / 2), spot(place, -jog))
            self.out.append(Line("dim", points))
            where, anchor = spot(place, -jog - 0.3 * em), "start" if axis == 0 else "end"
            self.out.append(Text("size", *where, self.size(at), MID * em, anchor, turned=axis == 0))
        longest = max(long(self.size(at)) for at in found)
        return jog + 0.3 * em + longest * MID * em

    def overall(self) -> None:
        door, em = self.door, self.em
        y, x = door.height + 2.4 * em, door.width + 2.4 * em
        self.span("dim", (0, y), (door.width, y))
        self.span("dim", (x, 0), (x, door.height))
        for at in (0, door.width):
            self.out.append(Line("dim", ((at, door.height + 0.5 * em), (at, y + 0.5 * em))))
        for at in (0, door.height):
            self.out.append(Line("dim", ((door.width + 0.5 * em, at), (x + 0.5 * em, at))))
        wide, high = self.size(door.width), self.size(door.height)
        self.out.append(Text("size", door.width / 2, y, wide, MID * em, halo=True))
        self.out.append(Text("size", x, door.height / 2, high, MID * em, turned=True, halo=True))
        self.out.append(Circle("origin", 0, 0, 0.35 * em))
        self.out.append(Text("size", -0.5 * em, -0.8 * em, "0,0", SMALL * em, "end"))

    # ---- The column ----

    def lists(self) -> list[tuple[str, list[Row]]]:
        """The tables, each with its name."""
        parts: list[Row] = [
            (tags, n, name or "not chosen yet", what)
            for name, n, what, tags in door_parts(self.door)[1:]
        ]
        lists: list[tuple[str, list[Row]]] = [
            ("Cutouts, by their centers", self.cutout_rows()),
            ("Behind the door", self.behind_rows()),
            ("Parts", [("Tag", "Qty", "Part", "Description"), *parts]),
        ]
        return [(name, rows) for name, rows in lists if len(rows) > 1]

    def column(self, x: float) -> tuple[float, float]:
        door, em = self.door, self.em
        small = SMALL * em
        wide = self.wide_of(self.lists())
        y = self.title(door.title or "Door", x, 0.0, wide)
        about = [
            ("Door", f"{self.size(door.width)} x {self.size(door.height)} {door.units}"),
            ("Sizes", "inches, unless a cutout says mm" if door.units == "in" else "mm"),
            ("Seen from", "the outside"),
        ]
        if door.depth is not None:
            about.append(
                ("Room", f"{self.size(door.depth)} {door.units} from the panel to the door")
            )
        for name, value in about:
            self.out.append(Text("head", x, y, name, small, "start"))
            self.out.append(Text("text", x + 7 * em, y, value, small, "start"))
            y += 1.4 * small
        return wide, self.tables(x, y + 1.4 * em)

    def tables(self, x: float, y: float) -> float:
        """The findings, the tables and the notes. Return where they end."""
        lists = self.lists()
        wide = self.wide_of(lists)
        if self.errors:
            y = self.lines("Errors", "error-text", [f.text for f in self.errors], x, y, wide)
        if self.warnings:
            said = [f.text for f in self.warnings]
            y = self.lines("Warnings", "low-size", said, x, y, wide)
        for name, rows in lists:
            y = self.table(name, rows, x, y)
        if notes := self.own_notes():
            y = self.lines("Notes", "head", notes, x, y, wide)
        return y

    def cutout_rows(self) -> list[Row]:
        rows: list[Row] = [("Tag", "From left", "From top", "Cutout")]
        for device in self.door.devices:
            part, unit = device.part, device.part.unit
            if part.with_door:
                continue
            wide, high = (f"{round(mm / unit, 3):g}" for mm in part.cutout)
            hole = f"{wide} {part.units} round" if part.round else f"{wide} x {high} {part.units}"
            rows.append((device.tag, *(self.size(mm) for mm in device.at), hole))
        return rows

    def behind_rows(self) -> list[Row]:
        """The room behind each device, to what is nearest, and what the makers ask for."""
        layout, rows = self.layout, [("Tag", "Reaches in", "Behind it", "Room left", "Recommended")]
        if self.door.depth is None:
            return []
        for device in self.door.devices:
            deep = device.part.depth
            if deep is None:
                rows.append((device.tag, "not known", "", "check it", ""))
                continue
            near = layout.nearest(device)
            free = self.door.depth - deep if near is None or near.free is None else near.free
            what = name_of(near.other) if near else "the subpanel"
            left = show(self.door, free) if free > -NEAR else f"hits by {show(self.door, -free)}"
            blind = any(b.device is device and b.free is None for b in layout.behind)
            asked = show(self.door, near.maker) if near and near.maker else ""
            rows.append((device.tag, show(self.door, deep), what, left + "?" * blind, asked))
        return list(rows)
