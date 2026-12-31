"""The size of the texts when another tool asks for larger ones: nothing on the drawing may break."""

import random
import runpy
from itertools import combinations
from pathlib import Path

import pytest

from dinrail import (
    Door,
    LayoutError,
    Subpanel,
    column,
    device,
    dinrail,
    duct,
    row,
    spacer,
)
from dinrail._draw import alone_of, table_of
from dinrail._draw_door import alone_of_door, table_of_door
from dinrail._helvetica import width
from dinrail._paper import clashes
from dinrail._scene import STYLES, Circle, Rect, Text
from dinrail._tree import Device

EXAMPLES = Path(__file__).parents[1] / "examples"
PARTS = (
    *("GMCB-3D-1", "PSR-24-120-3", "C0-10DD2E-D", "C0-04THM", "KN-T12GRY", "KPR-SCE-24VACDC-1"),
    *("RS4N-DE", "ZL-RTB20", "SC-E04P-24VAC+SZ-A11T+TK26E", "C2-03CPU", "NOPE"),
)
# With these, larger text once broke what the usual size only touched.
ONCE_BROKEN = (9, 457, 668, 1093, 1141, 2021, 2049, 2050, 2115, 2132, 5009, 5060)


def devices(r, name, labels):
    for n in range(r.randint(0, 4)):
        if r.random() < 0.2:
            spacer(r.choice([None, 0.5, 1]))
        tag = f"{name}{n}" if r.random() < 0.97 else "TWICE"
        label = "Conveyor 4 run" if labels and n % 2 else ""
        device(tag, part=r.choice(PARTS), count=r.choice([1, 1, 1, 3]), label=label)


def block(r, depth, tag, labels):
    """A few random ducts, rails and blocks. The numbers of ONCE_BROKEN rely on the order in here."""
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
    wide, high = width(t.text, STYLES[t.style].bold) * t.size, 0.72 * t.size
    before = {"start": 0.0, "middle": wide / 2, "end": wide}[t.anchor]
    if t.turned:
        return t.x - high / 2, t.y - wide + before, t.x + high / 2, t.y + before
    return t.x - before, t.y - high / 2, t.x - before + wide, t.y + high / 2


def on_each_other(scene):
    texts = [t for t in scene.shapes if isinstance(t, Text) and t.style != "behind-tag"]
    return [
        (s.text, t.text)
        for s, t in combinations(texts, 2)
        for a, b in [(printed(s), printed(t))]
        if min(a[2], b[2]) - max(a[0], b[0]) > 0.3 and min(a[3], b[3]) - max(a[1], b[1]) > 0.3
    ]


def on_another_device(layout, scene):
    """The tags and numbers on a device that isn't theirs, by the places in the layout alone."""
    out = []
    for t in scene.shapes:
        if not isinstance(t, Text) or t.style not in ("tag", "size", "low-size"):
            continue
        left, top, right, bottom = printed(t)
        for p in layout.placed:
            if not isinstance(p.item, Device) or t.text.split(" (")[0] == p.item.tag:
                continue
            across = min(right, p.x + p.width) - max(left, p.x)
            if across > 0.3 and min(bottom, p.y + p.height) - max(top, p.y) > 0.3:
                out.append((t.text, p.item.tag))
    return out


def words(scene):
    """The smallest size of each word."""
    out = {}
    for t in scene.shapes:
        if isinstance(t, Text) and t.style in ("tag", "detail", "size", "low-size"):
            for word in t.text.split():
                out[word] = min(t.size, out.get(word, t.size))
    return out


def tag_sizes(scene):
    return sorted(
        (t.text, t.size) for t in scene.shapes if isinstance(t, Text) and t.style == "tag"
    )


def check(usual, larger, layout=None):
    """Larger text breaks nothing. If there is no room for it, the drawing is the usual one."""
    assert larger.em >= usual.em
    if larger.em == usual.em:
        assert larger == usual
        return
    assert on_each_other(larger) == clashes(larger.shapes) == []
    assert layout is None or on_another_device(layout, larger) == []
    for (tag, before), (same, after) in zip(tag_sizes(usual), tag_sizes(larger), strict=True):
        assert tag == same and after >= before - 0.01
    now = words(larger)
    assert not [w for w, size in words(usual).items() if now.get(w, size) < size - 0.01]
    for t in larger.shapes:
        if isinstance(t, Text):
            left, top, right, bottom = printed(t)
            assert larger.x <= left and right <= larger.x + larger.width
            assert larger.y <= top and bottom <= larger.y + larger.height


@pytest.mark.parametrize("labels", [False, True])
@pytest.mark.parametrize("seed", [*range(50), *ONCE_BROKEN])
def test_larger_text_breaks_no_random_panel(seed, labels):
    try:
        layout = random_layout(seed, labels)
    except LayoutError:
        pytest.skip("a mistake in the layout")
    (usual, notes), (larger, more) = alone_of(layout), alone_of(layout, 100)
    check(usual, larger, layout)
    assert set(more) <= set(notes)


@pytest.mark.parametrize("name, least", [("tumbler", 1.5), ("amc", 1.2)])
def test_the_examples_have_room_for_larger_text(name, least):
    layout = runpy.run_path(str(EXAMPLES / f"{name}.py"))["panel"].layout()
    (usual, notes), (larger, more) = alone_of(layout), alone_of(layout, 100)
    check(usual, larger, layout)
    assert larger.em > least * usual.em
    assert more == notes
    assert clashes(usual.shapes) == []


def test_a_door_has_larger_text_too():
    with Subpanel(width=20, height=24) as panel:
        duct("1x3")
        with dinrail():
            device("PLC1", part="C0-10DD2E-D")
    with Door(width=20, height=24, panel=panel, depth=8) as door:
        device("HMI1", part="CM5-T4W", at=(10, 5))
        device("PB1", part="GCX1100", at=(12, 18), label="Start")
        device("PB2", part="GCX1100", at=(14.5, 18), label="Stop the pump")
    layout = door.layout()
    usual, larger = alone_of_door(layout), alone_of_door(layout, 100)
    check(usual, larger)
    assert larger.em > usual.em
    assert table_of_door(layout, 100).em == larger.em


def test_the_text_is_as_large_as_asked_and_the_picture_says_so():
    with Subpanel(width=20, height=20) as panel, dinrail():
        device("CB1", part="GMCB-3D-1")
    usual = panel.picture()
    assert usual.text == pytest.approx(20 * 25.4 / 62)
    for asked in (5, 10):  # smaller, and larger
        picture, table = panel.picture(text=asked), panel.table.picture(text=asked)
        assert picture.text == table.text == asked
        assert f"font-size: {asked}px" in picture.svg
    assert panel.picture(text=usual.text) == usual


def test_a_slim_device_keeps_the_size_of_its_tag():
    with Subpanel(width=36, height=36) as panel:
        duct("1.5x3")
        with dinrail():
            device("CB1", part="GMCB-3D-1")
            device("GND1", part="KN-T12GRY")
            device("PLC1", part="C0-10DD2E-D")
            device("CR1", part="KPR-SCE-24VACDC-1")
            device("KA1", part="RS4N-DE")
            device("GND2", part="KN-T12GRY")
        duct("1.5x3")
    layout = panel.layout()
    usual, larger = alone_of(layout)[0], alone_of(layout, 100)[0]
    check(usual, larger, layout)
    assert larger.em > 1.5 * usual.em


@pytest.mark.parametrize("more", [1.05, 1.35, 3])
@pytest.mark.parametrize(
    "size, part, label",
    [(48, "GMCB-3D-1", "Stop the pump"), (36, "ZL-RTB20", "Main disconnect")],
)
def test_a_label_that_turns_does_not_get_smaller(size, part, label, more):
    with Subpanel(width=size, height=size) as panel:
        duct("1.5x3")
        with dinrail():
            device("CB1", part=part, label=label)
        duct("1.5x3")
    layout = panel.layout()
    usual = alone_of(layout)[0]
    check(usual, alone_of(layout, more * usual.em)[0], layout)


def test_a_larger_tag_stays_off_the_device_above_it():
    with Subpanel(width=24, height=24, spacing="tight") as panel:
        duct("1.5x3")
        with dinrail():
            device("PS1", part="PSR-24-120-3")
        with dinrail():
            device("CR1", part="KPR-SCE-24VACDC-1")
        duct("1.5x3")
    layout = panel.layout()
    usual, larger = alone_of(layout)[0], alone_of(layout, 100)[0]
    check(usual, larger, layout)
    assert larger.em > usual.em


@pytest.mark.parametrize("size", [0, -5, float("nan"), float("-inf"), True, "6"])
def test_a_size_with_no_meaning_is_refused(size):
    with Subpanel(width=20, height=20) as panel, dinrail():
        device("CB1", part="GMCB-3D-1")
    for drawing in (panel, panel.table):
        with pytest.raises(LayoutError, match="text must be"):
            drawing.picture(text=size)


def test_the_tables_have_the_text_that_the_panel_has_room_for():
    layout = runpy.run_path(str(EXAMPLES / "tumbler.py"))["panel"].layout()
    assert table_of(layout, 100).em == alone_of(layout, 100)[0].em < 100


def test_each_kind_of_clash_is_found():
    box = Rect("device", 0, 0, 20, 20)
    tag = Text("tag", 10, 10, "CB1", 5, over="device")
    assert clashes([box, tag]) == []  # it is on its own device
    # A tag that belongs above its device can end up on another one.
    assert clashes([box, Text("tag", 10, 10, "CR1", 5)]) == [("CR1", "device")]
    over = Text("size", 12, 11, "3 1/2", 5)
    assert clashes([tag, over]) == [("CB1", "3 1/2")]
    assert clashes([box, Text("tag", 25, 10, "CB2 (3)", 5)]) == [("CB2 (3)", "device")]
    assert clashes([Circle("device", 0, 0, 11), Text("tag", 15, 0, "PB2", 5)]) == [
        ("PB2", "device")
    ]
    # Labels that only touch read as one text.
    start, stop = Text("detail", 0, 0, "Start", 5, "end"), Text("detail", 1, 0, "Stop", 5, "start")
    assert clashes([start, stop]) == [("Start", "Stop")]
    assert clashes([start, Text("detail", 4, 0, "Stop", 5, "start")]) == []
    on_duct = Text("detail", 10, 10, "2x3", 5, over="duct")
    assert clashes([Rect("duct", 0, 0, 20, 20), on_duct]) == []
    assert clashes([Rect("duct", 0, 0, 20, 20), tag]) == [("CB1", "duct")]
    assert clashes([tag, Text("behind-tag", 10, 10, "PLC1", 5)]) == []  # the door hides that one
