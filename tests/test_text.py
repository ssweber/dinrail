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

EXAMPLES = Path(__file__).parents[1] / "examples"
PARTS = (
    *("GMCB-3D-1", "PSR-24-120-3", "C0-10DD2E-D", "C0-04THM", "KN-T12GRY", "KPR-SCE-24VACDC-1"),
    *("RS4N-DE", "ZL-RTB20", "SC-E04P-24VAC+SZ-A11T+TK26E", "C2-03CPU", "NOPE"),
)
# With these, larger text once broke what the usual size only touched.
ONCE_BROKEN = (9, 1093, 1141, 2021, 2049, 2050, 2115, 2132, 5009, 5060)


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


def check(usual, larger):
    """Larger text breaks nothing. If there is no room for it, the drawing is the usual one."""
    assert larger.em >= usual.em
    if larger.em == usual.em:
        assert larger == usual
        return
    assert on_each_other(larger) == clashes(larger.shapes) == []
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
    check(usual, larger)
    assert set(more) <= set(notes)


@pytest.mark.parametrize("name, least", [("tumbler", 1.5), ("amc", 1.2)])
def test_the_examples_have_room_for_larger_text(name, least):
    layout = runpy.run_path(str(EXAMPLES / f"{name}.py"))["panel"].layout()
    (usual, notes), (larger, more) = alone_of(layout), alone_of(layout, 100)
    check(usual, larger)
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


def test_the_tables_have_the_text_that_the_panel_has_room_for():
    layout = runpy.run_path(str(EXAMPLES / "tumbler.py"))["panel"].layout()
    assert table_of(layout, 100).em == alone_of(layout, 100)[0].em < 100


def test_each_kind_of_clash_is_found():
    box = Rect("device", 0, 0, 20, 20)
    tag = Text("tag", 10, 10, "CB1", 5)
    assert clashes([box, tag]) == []  # it is on its own device
    assert clashes([box, tag, Text("size", 12, 11, "3 1/2", 5)]) == [("CB1", "3 1/2")]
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
