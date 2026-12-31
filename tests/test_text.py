"""The texts on a drawing: the name of each device in its own box, and nothing on anything else."""

import random
import runpy
from itertools import combinations
from pathlib import Path

import pytest

from dinrail import Door, LayoutError, Subpanel, column, device, dinrail, duct, row, spacer
from dinrail._draw import alone_of, sizes_of
from dinrail._draw_door import alone_of_door
from dinrail._dxf import _broken
from dinrail._helvetica import width
from dinrail._layout import Layout
from dinrail._lists import holes_of, on_tape
from dinrail._names import names_of
from dinrail._scene import NARROW, STYLES, Line, Rect, Text
from dinrail._tree import Device
from dinrail.hardware.generic import Relay

EXAMPLES = Path(__file__).parents[1] / "examples"
PARTS = (
    *("GMCB-3D-1", "PSR-24-120-3", "C0-10DD2E-D", "C0-04THM", "KN-T12GRY", "KPR-SCE-24VACDC-1"),
    *("RS4N-DE", "ZL-RTB20", "SC-E04P-24VAC+SZ-A11T+TK26E", "C2-03CPU", "NOPE"),
)
# The number of a gap is on the name above a slim device there.
KNOWN = (29, 84)


def devices(r, name, labels):
    for n in range(r.randint(0, 4)):
        if r.random() < 0.2:
            spacer(r.choice([None, 0.5, 1]))
        tag = f"{name}{n}" if r.random() < 0.97 else "TWICE"
        label = "Conveyor 4 run" if labels and n % 2 else ""
        device(tag, part=r.choice(PARTS), count=r.choice([1, 1, 1, 3]), label=label)


def block(r, depth, tag, labels):
    """A few random ducts, rails and blocks. The numbers of the panels rely on the order in here."""
    for i in range(r.randint(1, 4)):
        kind, name = r.random(), f"{tag}{i}_"
        if kind < 0.3:
            duct(r.choice(["1.5x3", "1x3", "2x3"]))
        elif kind < 0.75:
            with dinrail(
                r.choice(["35x7.5", "35x15"]),
                grow=r.choice([0, 0, 1, 2]),
                vertical=r.random() < 0.2,
                length=r.choice([None, None, None, 6]),
                at=r.choice([None] * 6 + [7, 12]),
                spacing=r.choice([None, None, "tight", "normal"]),
            ):
                devices(r, name, labels)
        elif kind < 0.82:
            device(name + "T", part=r.choice(["PH50MLI", "PH50MLI", "GMCB-3D-1"]))
        elif kind < 0.87:
            spacer(r.choice([None, 1]))
        elif depth < 3:
            with (row if r.random() < 0.5 else column)(grow=r.choice([0, 1])):
                block(r, depth + 1, name, labels)


def random_layout(seed, labels):
    r = random.Random(seed)
    sizes = [12, 20, 24, 36, 60]
    wide, high, spacing = r.choice(sizes), r.choice(sizes), r.choice(["normal", "tight"])
    with Subpanel(width=wide, height=high, spacing=spacing) as panel:
        block(r, 0, "D", labels)
    return panel.layout()


def printed(t):
    """The box of the letters alone, worked out apart from the one that dinrail uses."""
    style = STYLES[t.style]
    wide, high = width(t.text, style.bold) * t.size, 0.72 * t.size
    wide *= NARROW if style.narrow else 1
    before = {"start": 0.0, "middle": wide / 2, "end": wide}[t.anchor]
    if t.turned:
        return t.x - high / 2, t.y - wide + before, t.x + high / 2, t.y + before
    return t.x - before, t.y - high / 2, t.x - before + wide, t.y + high / 2


def box(r):
    return r.x, r.y, r.x + r.width, r.y + r.height


def meets(a, b, by=0.3):
    return min(a[2], b[2]) - max(a[0], b[0]) > by and min(a[3], b[3]) - max(a[1], b[1]) > by


def within(a, b, by=0.0):
    return b[0] - by <= a[0] and b[1] - by <= a[1] and a[2] <= b[2] + by and a[3] <= b[3] + by


def texts_of(scene):
    return [t for t in scene.shapes if isinstance(t, Text) and t.style != "behind-tag"]


def on_each_other(scene):
    pairs = combinations(texts_of(scene), 2)
    return [(s.text, t.text) for s, t in pairs if meets(printed(s), printed(t))]


def masks_of(scene):
    return [s for s in scene.shapes if isinstance(s, Rect) and s.style.startswith("mask")]


def tags_of(scene):
    return {t.text.split(" (")[0]: t for t in scene.shapes if getattr(t, "style", "") == "tag"}


def every_mark_is_whole(layout, scene):
    """The shop drills from the marks of the holes, so no rectangle may be in front of one."""
    marks = [i for i, s in enumerate(scene.shapes) if isinstance(s, Line) and s.style == "hole"]
    last = max((scene.shapes.index(m) for m in masks_of(scene)), default=-1)
    assert len(marks) == 2 * sum(len(holes_of(p)) for p in layout.placed)
    assert not marks or min(marks) > last


def every_number_is_at_its_line(layout, scene):
    """The number at the end of each line outside the panel says where on the panel it starts."""
    units = (layout.panel if isinstance(layout, Layout) else layout.door).units
    texts = [t for t in texts_of(scene) if t.style == "size"]
    for line in scene.shapes:
        if not (isinstance(line, Line) and line.style == "dim" and len(line.points) == 3):
            continue
        (x, y), (bend, _), (u, v) = line.points
        across = x == bend  # above or below, so it says how far from the left
        flat = [t for t in texts if t.anchor == "middle" and abs(t.x - u) < 1e-6]
        near = min(
            (t for t in texts if t.anchor != "middle" or t in flat),
            key=lambda t: abs(t.x - u) + abs(t.y - v),
        )
        assert near.text == on_tape(units, x if across else y)


def no_outline_is_cut(layout, scene):
    for p in layout.placed:
        if isinstance(p.item, Device):
            for mask in masks_of(scene):
                assert not meets(box(mask), box(p)) or within(box(mask), box(p))


def check(layout, scene, notes):
    """What is true of every panel, even one with errors."""
    names = names_of(layout, scene.em)
    for p in layout.placed:
        if not isinstance(p.item, Device) or not p.item.tag:
            continue
        name = names[p.item]
        for text in name.texts:
            assert within(printed(text), box(p))
        shown = " ".join(t.text for t in name.texts)
        assert not p.item.label or not name.label or p.item.label in shown
        assert p.item.tag in tags_of(scene)
        if p.item.label and not name.label:
            said = {word for t in texts_of(scene) for word in t.text.split()}
            assert f"{p.item.tag}: {p.item.label}" in notes or set(p.item.label.split()) <= said
    for text in texts_of(scene):
        assert within(printed(text), box(scene))
    every_mark_is_whole(layout, scene)
    every_number_is_at_its_line(layout, scene)
    shapes = [s for s in scene.shapes if getattr(s, "style", "") != "behind-tag"]
    first = next(i for i, s in enumerate(shapes) if isinstance(s, Text))
    assert all(isinstance(s, Text) for s in shapes[first:])  # so that no rectangle hides one


@pytest.mark.parametrize("labels", [False, True])
@pytest.mark.parametrize("seed", range(100))
def test_no_random_panel_loses_a_text_or_has_one_on_another(seed, labels):
    try:
        layout = random_layout(seed, labels)
    except LayoutError:
        pytest.skip("a mistake in the layout")
    scene, notes = alone_of(layout)
    check(layout, scene, notes)
    if seed in KNOWN or any(f.level == "error" for f in layout.findings):
        return
    assert on_each_other(scene) == []
    no_outline_is_cut(layout, scene)


@pytest.mark.parametrize("name", ["tumbler", "amc"])
def test_the_examples_have_every_text_apart(name):
    layout = runpy.run_path(str(EXAMPLES / f"{name}.py"))["panel"].layout()
    scene, notes = alone_of(layout)
    check(layout, scene, notes)
    assert on_each_other(scene) == []
    no_outline_is_cut(layout, scene)  # such as that of CB5, by the name above GX1


def names(*devices, size=36, **options):
    """The names on one rail, by their tags."""
    with Subpanel(width=size, height=size) as panel, dinrail(**options):
        for tag, part, label in devices:
            device(tag, part=part, label=label)
    return tags_of(alone_of(panel.layout())[0])


BREAKER = "GMCB-3D-1"


def relay(wide, high=3.0):
    return Relay(f"R{wide}", width=wide, height=high, center=high / 2, look="")


def test_the_flat_names_of_a_rail_have_one_size_and_one_line():
    wide, middle = relay(3), relay(1.3)
    found = names(("CB1", wide, "Servo drive"), ("CB2", middle, ""), ("CB3", wide, ""))
    assert len({t.size for t in found.values()}) == len({t.y for t in found.values()}) == 1
    # The one with the least room sets the size. Alone, a wide one is larger.
    assert found["CB1"].size < names(("CB1", wide, "Servo drive"))["CB1"].size


def test_a_name_with_no_room_at_that_size_is_turned_and_as_large_as_it_can_be():
    found = names(("CB1", relay(3), ""), ("SUPPLY1", relay(1.2), ""))
    assert not found["CB1"].turned
    assert found["SUPPLY1"].turned
    # It holds nobody back.
    assert found["CB1"].size == names(("CB1", relay(3), ""))["CB1"].size


def test_each_rail_has_a_size_of_its_own():
    with Subpanel(width=36, height=36) as panel:
        for tag, part in (("A", relay(3)), ("B", relay(1.5))):
            with dinrail():
                device(f"CB{tag}1", part=relay(3))
                device(f"CB{tag}2", part=part)
    found = tags_of(alone_of(panel.layout())[0])
    assert found["CBA1"].size == found["CBA2"].size > found["CBB1"].size == found["CBB2"].size


def test_parts_screwed_on_side_by_side_are_a_row_too():
    with Subpanel(width=40, height=20) as panel, row():
        device("T1", part="PH50MLI")
        device("DRV1", part="SV2A-2075+SV2-CM-MODTCP", label="Servo drive")
    found = tags_of(alone_of(panel.layout())[0])
    assert found["T1"].size == found["DRV1"].size and found["T1"].y == found["DRV1"].y


@pytest.mark.parametrize("size", [48, 60, 72])
@pytest.mark.parametrize("label", ["Control power", "Control power transformer"])
def test_a_name_never_hides_the_mark_of_a_hole(size, label):
    with Subpanel(width=size, height=size) as panel:
        device("T1", part="PH50MLI", label=label)
    layout = panel.layout()
    check(layout, *alone_of(layout))
    drawn = [s for s in _broken(alone_of(layout)[0].shapes) if getattr(s, "style", "") == "hole"]
    assert len(drawn) == 8  # whole in a DXF too: two lines for each of four holes


def test_no_rectangle_hides_a_name_beside_other_sizes():
    with Subpanel(width=60, height=60) as panel, dinrail():
        device("TB1", part="KN-T12GRY", count=12)
        device("GND1", part="KN-T12GRY")
    shapes = sizes_of(panel.layout()).shapes
    for i, mask in enumerate(shapes):
        if isinstance(mask, Rect) and mask.style == "mask":
            under = [t for t in shapes[:i] if isinstance(t, Text)]
            assert not [t.text for t in under if meets(box(mask), printed(t))]


def test_a_label_with_no_room_does_not_turn_the_name():
    found = names(("A1", BREAKER, ""), ("A2", BREAKER, "Compressor contactor"), size=48)
    assert not found["A2"].turned
    assert found["A1"].size == found["A2"].size and found["A1"].y == found["A2"].y


def test_a_name_is_not_turned_if_that_loses_its_label():
    found = names(("A1", "RS4N-DE", ""), ("K1", "RS4N-DE", "Main supply to the drives"))
    assert not found["K1"].turned
    assert found["K1"].size < found["A1"].size


def test_the_name_of_a_button_never_hides_the_cutout_below_it():
    with Door(width=36, height=36) as door:
        device("PB1", part="GCX1100", at=(5, 4), label="Start the conveyor")
        device("PB2", part="GCX1100", at=(5, 6), label="Stop")
    shapes = alone_of_door(door.layout()).shapes
    cut = [i for i, s in enumerate(shapes) if getattr(s, "style", "").startswith("cutout")]
    assert len(cut) == 6  # a circle and a cross for each
    assert min(cut) > max(i for i, s in enumerate(shapes) if getattr(s, "style", "") == "mask")


@pytest.mark.parametrize("size, count, least", [(60, 16, 0.4), (72, 16, 0.35), (84, 24, 0.45)])
def test_a_small_name_on_a_vertical_rail_is_the_larger_of_its_two_forms(size, count, least):
    with Subpanel(width=size, height=size) as panel, dinrail(vertical=True):
        device("TB-FIELD", part="KN-T12GRY", count=count)
    scene, _ = alone_of(panel.layout())
    assert tags_of(scene)["TB-FIELD"].size > least * scene.em


def test_an_end_bracket_with_a_tag_does_not_hold_back_the_other_names():
    with Subpanel(width=20, height=20) as panel, dinrail(brackets=False):
        device("CB1", part=BREAKER)
        device("E", part="KN-EB3")
    found = tags_of(alone_of(panel.layout())[0])
    assert found["E"].size < found["CB1"].size == names(("CB1", BREAKER, ""), size=20)["CB1"].size


def test_a_name_on_a_vertical_rail_is_never_above_its_part():
    with Subpanel(width=36, height=36) as panel, dinrail(vertical=True):
        device("GND1", part="KN-T12GRY", label="Ground of the door")
    layout = panel.layout()
    scene, notes = alone_of(layout)
    check(layout, scene, notes)
    assert all(name.texts for name in names_of(layout, scene.em).values())


def screwed(*lefts):
    """Parts that are screwed on, each with its left edge this far from the one before."""
    with Subpanel(width=60, height=60) as panel, row():
        for i, left in enumerate(lefts):
            spacer(left)
            device(f"T{i}", part="PH50MLI")
    return alone_of(panel.layout())[0]


def sizes_beyond(scene, turned):
    """The numbers above and below the panel. Its own size is there too, and flat."""
    high = 60 * 25.4
    return [
        t.text
        for t in texts_of(scene)
        if t.style == "size" and t.text != "0,0" and t.turned == turned and not 0 <= t.y <= high
    ]


def test_the_numbers_above_and_below_a_panel_lie_flat():
    scene = screwed(5, 5)
    assert not sizes_beyond(scene, turned=True)
    assert len(sizes_beyond(scene, turned=False)) == 3
    assert not [t.text for t in texts_of(scene) if " of T" in t.text]


def test_numbers_that_are_too_crowded_to_lie_flat_are_turned():
    with Subpanel(width=60, height=60) as panel, row(grow=1):
        for _ in range(9):
            duct("1x3")
            spacer(0.4)
    layout = panel.layout()
    scene, notes = alone_of(layout)
    check(layout, scene, notes)
    assert len(sizes_beyond(scene, turned=True)) == 9
    assert on_each_other(scene) == []


def test_a_flat_number_is_near_its_line():
    with Subpanel(width=60, height=60) as panel, row(grow=1):
        for gap in (8, 0.4, 8, 0.4, 8):
            duct("1x3")
            spacer(gap)
    scene, _ = alone_of(panel.layout())
    assert not sizes_beyond(scene, turned=True)
    flat = [s for s in scene.shapes if isinstance(s, Line) and len(s.points) == 3]
    steps = [s.points[2][0] - s.points[0][0] for s in flat if s.points[0][0] == s.points[1][0]]
    assert max(steps) <= 3 * scene.em and any(steps)
    assert on_each_other(scene) == []


def test_the_names_and_numbers_of_a_door_hide_no_line_of_a_device():
    with Door(width=20, height=24) as door:
        device("HMI1", part="CM5-T4W", at=(10, 5))
        device("PB1", part="GCX1100", at=(12, 18), label="Start")
        device("PB2", part="GCX1100", at=(14.5, 18), label="Stop the pump")
    scene = alone_of_door(door.layout())
    assert on_each_other(scene) == []
    every_number_is_at_its_line(door.layout(), scene)
    above = [t for t in texts_of(scene) if t.style == "size" and t.y < 0 and t.text != "0,0"]
    assert sorted(t.text for t in above) == ["10", "12", "14 1/2"]
    assert not any(t.turned for t in above)
