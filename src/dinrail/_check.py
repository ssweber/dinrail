"""Judge a layout that has its positions. Each check returns findings, and none of them stops the
drawing: it shows the user what is wrong.
"""

from __future__ import annotations

from collections.abc import Iterator
from math import ceil
from pathlib import Path

from ._arrange import on_bolt
from ._gaps import ENDS, needs_of, no_makers_gap, shop_gap
from ._layout import NEAR, Clearance, Finding, Item, Layout, Placed
from ._lists import between_ends, cut_of
from ._parts import OnRail, ScrewedDown
from ._sizes import larger
from ._tree import UNITS, Box, Device, Door, Duct, Node, Rail, Site, Spacing, Subpanel, X, Y

SLACK = NEAR + 1e-6  # the grid may round NEAR away, so a finding starts just past it


def check(layout: Layout) -> tuple[Finding, ...]:
    return tuple(f for one in CHECKS for f in one(layout))


def show(panel: Subpanel | Door, mm: float) -> str:
    """A size in the panel's unit, as a finding prints it."""
    # A tie rounds up, on every version of Python: 26.625 may come out of the sums a hair lower.
    value = mm / UNITS[panel.units] + 1e-6
    return f"{value:.2f} in" if panel.units == "in" else f"{value:.1f} mm"


def bare(panel: Subpanel | Door, mm: float) -> str:
    """The same, without the unit."""
    return show(panel, mm).split()[0]


def devices_of(panel: Subpanel) -> Iterator[tuple[Device, Rail | None, Spacing]]:
    """Each device in the order of the file, with its rail and the spacing that counts for it."""

    def visit(node: Node, rail: Rail | None) -> Iterator[tuple[Device, Rail | None, Spacing]]:
        if isinstance(node, Device):
            yield node, rail, rail.spacing if rail else panel.spacing
        elif isinstance(node, Box | Rail):
            for item in node.items:
                yield from visit(item, node if isinstance(node, Rail) else rail)

    return visit(panel.body, None)


def devices(layout: Layout) -> Iterator[Finding]:
    """A tag that is used twice, a part with no size, and a part in the wrong kind of place."""
    tags: dict[str, Site] = {}
    for device, rail, _ in devices_of(layout.panel):
        tag, name, part = device.tag, device.part_number, device.part
        if device.bracket and not tag:
            continue
        if tag in tags:
            first = tags[tag]
            text = f"{tag} is already placed at {Path(first.file).name}:{first.line}."
            yield Finding("error", text, device.site, (device,))
        tags.setdefault(tag, device.site)
        called = f"{tag} ({name})" if name else tag
        if part is None:
            what = f"the part {name!r}" if name else f"{tag}, because it has no part"
            text = (
                f"dinrail has no size for {what}. The drawing shows a stand-in. Give the size with a "
                f"type from dinrail.hardware.generic."
            )
        elif rail and isinstance(part, ScrewedDown):
            text = f"{called} doesn't clip onto a rail. It is screwed to the panel."
        elif not rail and isinstance(part, OnRail):
            text = f"{called} clips onto a rail. Put it inside `with dinrail():`."
        else:
            continue
        yield Finding("error", text, device.site, (device,))


def centers(layout: Layout) -> Iterator[Finding]:
    """The parts that nobody gave the place of the rail for."""
    found = [
        device
        for device, _, _ in devices_of(layout.panel)
        if isinstance(device.part, OnRail) and device.part.centered
    ]
    if found:
        tags = ", ".join(dict.fromkeys(device.tag or device.part_number for device in found))
        text = (
            f"Nobody said where the rail is on {tags}, so it is drawn halfway up. Measure from the "
            f"top of the part down to the middle of the rail. In the layout, that is center=."
        )
        yield Finding("warning", text, found[0].site, tuple(found))


def shop_gaps(layout: Layout) -> Iterator[Finding]:
    """The parts whose maker says nothing about space, and what nobody has measured yet."""
    panel = layout.panel
    gaps: dict[float, list[Device]] = {}
    for device, rail, spacing in devices_of(panel):
        if no_makers_gap(device.part):
            most = layout.most[1 - rail.along if rail else Y]
            gap = shop_gap(device.part, spacing)
            gaps.setdefault(gap if most is None else min(gap, most), []).append(device)
    if gaps:
        each = "; ".join(
            f"{show(panel, gap)} for {', '.join(d.tag for d in some)}"
            for gap, some in sorted(gaps.items(), key=lambda one: one[0])
        )
        text = f"These have no maker's gap above and below, so they keep the shop's: {each}."
        yield Finding("info", text, panel.site, tuple(d for some in gaps.values() for d in some))
    for device, _, _ in devices_of(panel):
        if what := needs_of(device.part).unmeasured:
            text = f"Check {device.tag} by hand: {what}, and its size isn't known."
            yield Finding("info", text, device.site, (device,))


def room(layout: Layout) -> Iterator[Finding]:
    """A rail that is too short, and a device with less space than it needs or should have."""
    crowded = dict(layout.crowded)
    for placed in layout.placed:
        rail = placed.item
        if not isinstance(rail, Rail):
            continue
        if rail in crowded and rail.length is not None:
            text = (
                f"The rail is {show(layout.panel, rail.length)} long, and its devices need "
                f"{show(layout.panel, crowded[rail])}."
            )
            yield Finding("error", text, rail.site, (rail,))
        if layout.panel.cut_short and rail.length is not None and between_ends(layout, placed):
            text = (
                f"The rail is {show(layout.panel, rail.length)} long, and so is its opening. "
                f"Make it shorter, or let it grow, and it is cut to drop in."
            )
            yield Finding("warning", text, rail.site, (rail,))
        for clearance in layout.clearances:
            if clearance.rail is rail:
                yield from _one_side(layout.panel, clearance)
    if not any(layout.over):  # or else the layout doesn't fit, which has its own finding
        for clearance in layout.clearances:
            if clearance.rail is None:
                yield from _one_side(layout.panel, clearance)


def _one_side(panel: Subpanel, c: Clearance) -> Iterator[Finding]:
    device, free = c.device, show(panel, c.free + c.outside)
    where = f"{c.where} it" + (", to the edge of the panel" if c.outside else "")
    if c.free < -SLACK:
        # Along a rail, this means that the layout doesn't fit, which has its own finding.
        if c.side in ENDS:
            return
        level, text = (
            "error",
            f"{device.called} reaches {show(panel, -c.free)} into what is next to it.",
        )
    elif c.free < c.need - SLACK:
        why = needs_of(device.part).why
        level = "error"
        text = (
            f"{device.called} has {free} free {where}, "
            f"and {why} can't do with less than {show(panel, c.need + c.outside)}."
        )
    elif c.free < c.asked - SLACK and c.side not in ENDS:
        whose = "shop" if c.whose == "the shop" else "maker"
        level = "warning"
        text = (
            f"{device.called} has {free} free {where}. "
            f"By the {whose}'s gap, it should have {show(panel, c.asked + c.outside)}."
        )
    else:
        return
    yield Finding(level, text, device.site, (device,), (c,))


def pins(layout: Layout) -> Iterator[Finding]:
    """A rail or a duct that is pinned where something else already is."""
    panel, unit = layout.panel, UNITS[layout.panel.units]
    for item, amount in layout.clashes:
        what, at = "duct" if isinstance(item, Duct) else "rail", item.at or 0.0
        least = ceil((at + amount) / unit * 100 - 1e-6) / 100
        text = (
            f"The {what} at {at / unit:g} is {show(panel, amount)} too close to what is before it. "
            f"It fits at {least:g} or more."
        )
        yield Finding("error", text, item.site, (item,))


def places(layout: Layout) -> Iterator[Finding]:
    """What lies over something else, or over the edge of the panel, whatever put it there. The other
    checks look at the gaps next to an item. This one looks at the drawing.
    """
    if any(layout.over):
        return  # Everything has to move first, so where it lies now says nothing.
    panel = layout.panel
    clashes: set[Rail | Duct | Device] = {item for item, _ in layout.clashes}
    said = clashes | {rail for rail, _ in layout.crowded}
    said |= {
        c.rail or c.device
        for c in layout.clearances
        if c.side not in ENDS and c.free < -SLACK and not c.device.bracket
    }
    owner: dict[Device, Rail] = {}
    for placed in layout.placed:
        if isinstance(placed.item, Rail):
            owner |= dict.fromkeys(placed.item.devices, placed.item)

    def whole(placed: Placed) -> Rail | Duct | Device:
        """What moves as one: a rail with its devices, a duct, or a part that is screwed down."""
        item = placed.item
        return owner.get(item, item) if isinstance(item, Device) else item

    for placed in layout.placed:
        right, bottom = placed.x + placed.width, placed.y + placed.height
        out = max(-placed.x, -placed.y, right - panel.width, bottom - panel.height)
        if out > SLACK and whole(placed) not in said:
            said.add(whole(placed))
            text = f"{_named(placed.item, panel)} is over the edge of the panel."
            yield Finding("error", text, placed.item.site, (placed.item,))

    pairs: dict[tuple, tuple[Placed, Placed]] = {}
    for i, one in enumerate(layout.placed):
        for other in layout.placed[:i]:
            both = whole(other), whole(one)
            if both[0] is both[1] or not _over(one, other):
                continue
            # The clearances of a device say nothing about a device on another rail.
            rails = all(isinstance(item, Rail) for item in both)
            if (clashes if rails else said) & set(both):
                continue
            # A device says more than the rail under it, and its tag more than "an end bracket".
            now, best = (other, one), pairs.get(both)
            if best is None or _telling(now) > _telling(best):
                pairs[both] = now
    for both, (one, other) in pairs.items():
        text = f"{_named(one.item, panel)} and {_named(other.item, panel, start=False)}"
        text += " are on top of each other."
        for item in both:
            if isinstance(item, Rail | Duct) and item.at is not None:
                text += f" {_named(item, panel)} is pinned there."
        yield Finding("error", text, other.item.site, (one.item, other.item))


def _over(a: Placed, b: Placed) -> bool:
    return (
        min(a.x + a.width, b.x + b.width) - max(a.x, b.x) > SLACK
        and min(a.y + a.height, b.y + b.height) - max(a.y, b.y) > SLACK
    )


def _telling(pair: tuple[Placed, Placed]) -> int:
    """How much the names of two items say."""
    return sum(
        2 if isinstance(p.item, Device) and p.item.tag else int(not isinstance(p.item, Rail))
        for p in pair
    )


def _named(item: Item, panel: Subpanel, start: bool = True) -> str:
    if isinstance(item, Device):
        name = item.called
    else:
        name = "The duct" if isinstance(item, Duct) else "The rail"
        if item.at is not None:
            name += f" at {item.at / UNITS[panel.units]:g}"
    named = isinstance(item, Device) and item.tag
    return name if start or named else name[0].lower() + name[1:]


def lengths(layout: Layout) -> Iterator[Finding]:
    """A rail or a duct with no length, because nothing gives its row or column a size."""
    if any(layout.over):
        return
    for placed in layout.placed:
        item = placed.item
        if isinstance(item, Rail | Duct) and cut_of(layout, placed) <= 0:
            what = "row" if placed.vertical else "column"
            text = (
                f"{_named(item, layout.panel)} has no length. Its {what} is only as "
                f"{'high' if placed.vertical else 'wide'} as what else is in it, or takes a share of "
                f"the space that is left with {what}(grow=1)."
            )
            yield Finding("error", text, item.site, (item,))


def less(layout: Layout) -> Iterator[Finding]:
    """Where the gaps are smaller than the makers recommend, by choice or to fit, in one finding."""
    panel = layout.panel
    under: dict[str, list[Clearance]] = {}
    for c in layout.clearances:
        wrong = c.free < c.need - SLACK or (c.free < c.asked - SLACK and c.side not in ENDS)
        chosen = not c.spacing.makers or c.asked < c.full - SLACK
        if chosen and not wrong and c.free < c.maker - SLACK:
            under.setdefault(c.device.tag, []).append(c)
    if under:
        each = "; ".join(
            f"{tag} has "
            + ", ".join(
                f"{bare(panel, c.free + c.outside)} of {show(panel, c.maker + c.outside)} {c.where} it"
                for c in some
            )
            for tag, some in under.items()
        )
        why = "To fit this panel, some" if layout.shrunk else "Some"
        text = f"{why} gaps are smaller than their makers recommend: {each}."
        about = tuple(c for some in under.values() for c in some)
        yield Finding("info", text, panel.site, clearances=about, small=True)


def fit(layout: Layout) -> Iterator[Finding]:
    """A layout that needs a larger panel, even with the smallest gaps."""
    panel, (wider, higher) = layout.panel, layout.over
    if not wider and not higher:
        return
    text = (
        f"The layout doesn't fit. It needs a subpanel of at least "
        f"{bare(panel, panel.width + wider)} x {show(panel, panel.height + higher)}, "
        f"and this one is {bare(panel, panel.width)} x {show(panel, panel.height)}."
    )
    if layout.tallest:
        height, device = layout.tallest
        text += f" The tallest row takes {show(panel, height)}, mostly for {device.called}."
    for size, _ in larger(panel, 1):
        unit = UNITS[panel.units]
        text += (
            f" The next common size that it fits is {size.width / unit:g} x "
            f"{size.height / unit:g} {panel.units}, in an enclosure {size.box_height / unit:g} "
            f"high and {size.box_width / unit:g} wide."
        )
    yield Finding("error", text, panel.site)


def bolts(layout: Layout) -> Iterator[Finding]:
    """An item on a bolt of the panel."""
    if any(layout.over):
        return  # Everything has to move first, so where it lies now says nothing.
    panel = layout.panel
    for bolt in panel.bolts:
        where = f"{show(panel, bolt[X])} from the left and {show(panel, bolt[Y])} from the top"
        for placed in layout.placed:
            if on_bolt(placed, bolt):
                item = placed.item
                what = "duct" if isinstance(item, Duct) else "rail"
                name = item.called if isinstance(item, Device) else f"The {what}"
                text = f"{name} covers the panel's bolt {where}."
                yield Finding("error", text, item.site, (item,))


CHECKS = (devices, centers, shop_gaps, room, pins, places, lengths, less, fit, bolts)
