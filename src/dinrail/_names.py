"""How the name of each device goes into its own box.

A name lies flat if it can, with what the device is for below it. The flat names of a rail have one
size and start at one height, so that a row reads as a row. That size is the largest one that suits
each name with room for the usual size. The other names are turned, each as large as its box allows.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, replace

from ._layout import Layout, Placed
from ._paper import SMALL, long, wrap
from ._scene import NARROW, Text
from ._tree import Device, Rail

# Shares of `em`.
MOST = 1.8  # the largest name
FLAT = 0.78  # the smallest name that still lies flat
TURNED = 0.6  # the smallest one that is turned
LEAST = 0.72  # the smallest text below a name
BESIDE = 0.5  # and beside a turned one

PITCH = 1.08  # from line to line below a name, as a share of their size


@dataclass(frozen=True)
class _Flat:
    tag: str
    size: float
    lines: tuple[str, ...]  # below the tag
    small: float
    style: str  # of those lines
    label: bool = True  # whether what the device is for is in there, if it says that

    @property
    def height(self) -> float:
        return self.size + PITCH * self.small * len(self.lines)

    def texts(self, x: float, top: float) -> list[Text]:
        first = top + self.size + PITCH * self.small / 2
        return [
            Text("tag", x, top + self.size / 2, self.tag, self.size),
            *(
                Text(self.style, x, first + i * PITCH * self.small, line, self.small)
                for i, line in enumerate(self.lines)
            ),
        ]


@dataclass(frozen=True)
class Name:
    texts: tuple[Text, ...]  # none if the name has no room in the box
    label: bool = True  # whether what the device is for is in there, if it says that


def names_of(layout: Layout, em: float) -> dict[Device, Name]:
    """The name of each device that has a tag."""
    out: dict[Device, Name] = {}
    for row in _rows(layout):
        flat = _one_size(row, em)
        middles = {d: p.y + p.height / 2 for p in row if isinstance(d := p.item, Device)}
        line = min((middles[d] - f.height / 2 for d, f in flat.items()), default=0.0)
        for p in row:
            device = p.item
            assert isinstance(device, Device)
            if not (lying := flat.get(device)):
                out[device] = _turned(p, device, em)
                continue
            top = middles[device] - lying.height / 2
            if not p.vertical:  # up to the line of its row, as far as its box allows
                top = min(top, max(line, p.y + min(0.25 * em, top - p.y)))
            out[device] = Name(tuple(lying.texts(p.x + p.width / 2, top)), lying.label)
    return out


def full_tag(device: Device) -> str:
    return device.tag + (f" ({device.count})" if device.count > 1 else "")


def _rows(layout: Layout) -> Iterator[list[Placed]]:
    """The devices of each rail, and those screwed to the panel side by side. An end bracket is
    narrow, so one with a tag has no say in the size of the others.
    """
    named = {p.item: p for p in layout.placed if isinstance(p.item, Device) and p.item.tag}
    for bracket in [d for d in named if d.bracket]:
        yield [named.pop(bracket)]
    for rail in [p.item for p in layout.placed if isinstance(p.item, Rail)]:
        yield [named.pop(d) for d in rail.devices if d in named]
    rows: list[list[Placed]] = []
    for p in named.values():
        for row in rows:
            if _beside(p, row[0]) and _beside(row[0], p):
                row.append(p)
                break
        else:
            rows.append([p])
    yield from rows


def _beside(p: Placed, other: Placed) -> bool:
    """Whether the middle of one is somewhere beside the other."""
    return other.y < p.y + p.height / 2 < other.y + other.height


def _one_size(row: list[Placed], em: float) -> dict[Device, _Flat]:
    """The names of a row that lie flat, at the size that they share."""
    most = {p: flat for p in row if (flat := _flat(p, em))}
    sizes = [flat.size for flat in most.values()]
    share = min([size for size in sizes if size >= em] or sizes, default=0.0)
    out: dict[Device, _Flat] = {}
    for p, flat in most.items():
        assert isinstance(p.item, Device)
        size, small = _upright(p, p.item, em)
        loses = bool(p.item.label) and flat.label and not small  # turned, it has no room for that
        if flat.size >= share or size <= flat.size or loses:
            out[p.item] = replace(flat, size=min(share, flat.size))
    return out


def _flat(p: Placed, em: float) -> _Flat | None:
    """The largest flat name. What the device is for is left out only if a turned name has no room
    for it either.
    """
    device = p.item
    assert isinstance(device, Device)
    if (flat := _flat_with(p, device, device.label, em)) or not device.label:
        return flat
    if _upright(p, device, em)[1]:
        return None
    alone = _flat_with(p, device, "", em)
    return replace(alone, label=False) if alone else None


def _flat_with(p: Placed, device: Device, label: str, em: float) -> _Flat | None:
    """The largest one, with the count on a line of its own if that makes it larger."""
    one = _flat_as(p, em, full_tag(device), "", label)
    if device.count == 1:
        return one
    two = _flat_as(p, em, device.tag, f"({device.count})", label)
    return two if two and (not one or two.size > 1.1 * one.size) else one


def _flat_as(p: Placed, em: float, tag: str, count: str, label: str) -> _Flat | None:
    size = min(MOST * em, 0.88 * p.width / long(tag, narrow=True))
    for small, style in ((SMALL, "detail"), (SMALL, "narrow"), (LEAST, "narrow")):
        narrow, high = style == "narrow", small * em
        room = p.width / high
        lines = [count] if count else []
        if label:
            lines += wrap(label, 0.94 * room / (NARROW if narrow else 1))
        left = 0.94 * p.height - PITCH * high * len(lines)
        if left < FLAT * em or any(long(line, narrow=narrow) > 0.95 * room for line in lines):
            continue
        size = min(size, left)
        return _Flat(tag, size, tuple(lines), high, style) if size >= FLAT * em else None
    return None


def _upright(p: Placed, device: Device, em: float) -> tuple[float, float]:
    """The size of a turned name, and that of the label beside it, or 0 if that has no room."""
    size = min(MOST * em, 0.92 * p.height / long(full_tag(device), narrow=True), 0.78 * p.width)
    if not device.label:
        return size, 0.0
    small = min(SMALL * em, 0.96 * p.height / long(device.label, narrow=True), 0.36 * p.width)
    left = 0.94 * p.width - 1.1 * small
    if small < BESIDE * em or left < min(size, 0.9 * em):
        return size, 0.0
    return min(size, left), small


def _turned(p: Placed, device: Device, em: float) -> Name:
    size, small = _upright(p, device, em)
    tag, x, y = full_tag(device), p.x + p.width / 2, p.y + p.height / 2
    if size < TURNED * em:
        if not p.vertical:
            return Name((), label=False)
        # There is no room above a device on a vertical rail, so its name is as small as it has to be.
        flat = min(0.88 * p.width / long(tag, narrow=True), 0.94 * p.height)
        small = Text("tag", x, y, tag, max(size, flat), turned=size > flat)
        return Name((small,), label=False)
    if not small:
        return Name((Text("tag", x, y, tag, size, turned=True),), label=False)
    left = x - (size + 1.05 * small) / 2
    label = Text("narrow", left + size + 0.55 * small, y, device.label, small, turned=True)
    return Name((Text("tag", left + size / 2, y, tag, size, turned=True), label))
