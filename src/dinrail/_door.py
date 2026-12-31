"""The devices in a door, and the room between them and what is on the panel behind it.

Both are seen from the outside, so with the panel centered behind the door, a place on one is a place
on the other. What a device has behind it is what its body covers in that view. The room there is the
depth of the enclosure, less how far each of the two reaches into it.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, replace

from ._check import SLACK, bare, devices_of, show
from ._gaps import gaps_of
from ._layout import NEAR, Finding, Placed
from ._lists import Row
from ._parts import UNITS
from ._tree import Device, Door, DoorDevice, Duct

Box = tuple[float, float, float, float]  # left, top, right, bottom


@dataclass(frozen=True)
class Behind:
    """Something on the panel behind the door, or behind a device in it."""

    device: DoorDevice | None  # None: the door itself
    other: Placed | None  # None: the bare panel
    free: float | None  # between the two. None: nobody gave the depth of one of them.
    maker: float  # what the makers of the two recommend, or 0


@dataclass(frozen=True)
class DoorLayout:
    door: Door
    panel: tuple[Placed, ...] = ()  # what is on the panel, at its place behind the door
    behind: tuple[Behind, ...] = ()
    findings: tuple[Finding, ...] = ()

    def nearest(self, device: DoorDevice) -> Behind | None:
        """What leaves the least room behind a device."""
        known = [b for b in self.behind if b.device is device and b.free is not None]
        return min(known, key=lambda b: b.free or 0.0, default=None)


def name_of(placed: Placed | None) -> str:
    if placed is None:
        return "the subpanel"
    item = placed.item
    if isinstance(item, Device):
        return item.tag or "an end bracket"
    return "the duct" if isinstance(item, Duct) else "the rail"


def front(device: DoorDevice) -> Box:
    return _around(device.at, (device.part.width, device.part.height))


def body(device: DoorDevice) -> Box:
    """What a device covers behind the door."""
    return _around(device.at, device.part.body)


def _around(at: tuple[float, float], size: tuple[float, float]) -> Box:
    (x, y), (wide, high) = at, size
    return x - wide / 2, y - high / 2, x + wide / 2, y + high / 2


def _box(placed: Placed) -> Box:
    return placed.x, placed.y, placed.x + placed.width, placed.y + placed.height


def _meet(a: Box, b: Box) -> bool:
    return all(a[i] < b[i + 2] - NEAR and b[i] < a[i + 2] - NEAR for i in (0, 1))


def arrange_door(door: Door) -> DoorLayout:
    layout = DoorLayout(door)
    if door.panel is not None:
        x, y = (door.width - door.panel.width) / 2, (door.height - door.panel.height) / 2
        placed = tuple(replace(p, x=p.x + x, y=p.y + y) for p in door.panel.layout().placed)
        layout = replace(layout, panel=placed)
        layout = replace(layout, behind=tuple(_behind(layout)))
    return replace(layout, findings=tuple(f for check in CHECKS for f in check(layout)))


def _behind(layout: DoorLayout) -> Iterator[Behind]:
    door = layout.door
    assert door.panel is not None and door.depth is not None
    bare_behind = set(door.devices)
    rails = {device: rail for device, rail, _ in devices_of(door.panel)}
    for placed in layout.panel:
        item = placed.item
        reach: float | None
        maker = 0.0
        if isinstance(item, Device):
            depth = item.part.depth if item.part else None
            rail = rails.get(item)
            reach = None if depth is None else depth + (rail.height if rail else 0.0)
            maker = gaps_of(item.part).door or 0.0
        else:
            reach = item.height
        free = None if reach is None else door.depth - reach
        yield Behind(None, placed, free, maker)
        for device in door.devices:
            if _meet(body(device), _box(placed)):
                deep = device.part.depth
                left = None if free is None or deep is None else free - deep
                if left is not None:
                    bare_behind.discard(device)
                yield Behind(device, placed, left, max(maker, device.part.gaps.behind or 0.0))
    for device in door.devices:
        if device in bare_behind and device.part.depth is not None:
            left = door.depth - device.part.depth
            yield Behind(device, None, left, device.part.gaps.behind or 0.0)


# ---- Findings ----


def _tags(layout: DoorLayout) -> Iterator[Finding]:
    seen: set[str] = {p.item.tag for p in layout.panel if isinstance(p.item, Device)}
    for device in layout.door.devices:
        if device.tag in seen:
            text = f"{device.tag} is used twice."
            yield Finding("error", text, device.site, (device,))
        seen.add(device.tag)


def _places(layout: DoorLayout) -> Iterator[Finding]:
    """A device that is over the edge of the door, or on another one."""
    door = layout.door
    for i, device in enumerate(door.devices):
        for box in (front(device),) if device.part.lock else (front(device), body(device)):
            if min(box) < -NEAR or box[2] > door.width + NEAR or box[3] > door.height + NEAR:
                text = f"{device.tag} is over the edge of the door."
                yield Finding("error", text, device.site, (device,))
                break
        for other in door.devices[:i]:
            if _meet(front(device), front(other)) or _meet(body(device), body(other)):
                text = f"{device.tag} and {other.tag} are on top of each other."
                yield Finding("error", text, device.site, (device, other))


def _behind_it(layout: DoorLayout) -> Iterator[Finding]:
    """A panel that can't be centered behind the door, such as behind one of two doors."""
    door, panel = layout.door, layout.door.panel
    if panel and (panel.width > door.width + NEAR or panel.height > door.height + NEAR):
        text = (
            "The panel is larger than the door. dinrail takes it to be centered behind the door, so "
            "check by hand what each device has behind it."
        )
        yield Finding("warning", text, door.site)


def _closing(layout: DoorLayout) -> Iterator[Finding]:
    """What the door hits when it closes."""
    door = layout.door
    for b in layout.behind:
        if b.free is None or b.free >= -SLACK:
            continue
        what = name_of(b.other)
        if b.device is None:
            assert b.other is not None
            text = (
                f"The door doesn't close. {what[0].upper()}{what[1:]} reaches "
                f"{show(door, (door.depth or 0.0) - b.free)} from the panel, and the door is at "
                f"{show(door, door.depth or 0.0)}."
            )
            yield Finding("error", text, b.other.item.site, (b.other.item,))
        elif b.free + (b.device.part.depth or 0.0) >= -SLACK:  # or else the door has its own
            text = (
                f"{b.device.tag} hits {what} when the door closes. It needs "
                f"{show(door, -b.free)} more."
            )
            yield Finding("error", text, b.device.site, (b.device,))


def _less(layout: DoorLayout) -> Iterator[Finding]:
    """Where there is less room than the makers recommend, in one finding."""
    door = layout.door
    each = [
        f"{name_of(b.other)} has {bare(door, b.free)} of {show(door, b.maker)} to "
        f"{b.device.tag if b.device else 'the door'}"
        for b in layout.behind
        if b.free is not None and -SLACK <= b.free < b.maker - SLACK
    ]
    if each:
        text = f"Some room is less than the makers recommend: {'; '.join(each)}."
        yield Finding("info", text, door.site, small=True)


def unknown(layout: DoorLayout) -> list[str]:
    """What has no depth, so that nobody knows if it fits."""
    if layout.door.panel is None:
        return []
    found = [d.tag for d in layout.door.devices if d.part.depth is None]
    for b in layout.behind:
        if b.device and b.free is None and b.device.part.depth is not None:
            found.append(name_of(b.other))
    return list(dict.fromkeys(found))


def _depths(layout: DoorLayout) -> Iterator[Finding]:
    if found := unknown(layout):
        text = f"dinrail has no depth for {', '.join(found)}, so check the room by hand."
        yield Finding("info", text, layout.door.site)


CHECKS = (_tags, _places, _behind_it, _closing, _less, _depths)


# ---- Lists ----


def cutouts(door: Door) -> list[Row]:
    """Each hole to cut, by its center from the top left corner of the door."""
    unit = UNITS[door.units]

    def decimal(mm: float) -> str:
        return f"{mm / unit:.3f}".rstrip("0").rstrip(".")

    rows: list[Row] = [
        (
            device.tag,
            device.part_number,
            *(decimal(mm) for mm in device.at),
            "round" if device.part.round else "rectangle",
            *(decimal(mm) for mm in device.part.cutout),
            door.units,
        )
        for device in door.devices
        if not device.part.with_door
    ]
    return [("tag", "part", "from left", "from top", "shape", "width", "height", "unit"), *rows]


def door_parts(door: Door) -> list[Row]:
    """Each part number, with how many there are, what it is and the tags."""
    devices = [d for d in door.devices if not d.part.with_door]
    count = Counter((d.part_number, d.part.what) for d in devices)
    rows: list[Row] = [
        (
            name,
            n,
            what,
            " ".join(d.tag for d in devices if (d.part_number, d.part.what) == (name, what)),
        )
        for (name, what), n in sorted(count.items())
    ]
    return [("part", "count", "what", "tags"), *rows]
