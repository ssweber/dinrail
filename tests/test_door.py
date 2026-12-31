"""The door: places, and the room behind it worked out by hand from the makers' depths, in mm."""

import csv
from typing import Any

import pytest

from dinrail import BackPanel, Door, LayoutError, device, dinrail, duct
from dinrail._door import cutouts, door_parts
from dinrail._draw_door import scene_of_door
from dinrail._scene import Circle, Rect, Text
from dinrail.hardware.generic import Gaps, Hmi, Lock, OnRail, PushButton, Relay, ScrewedDown

SIZE: Any = {"width": 1.0, "height": 2.0, "center": 1.0}


def near(value):
    return pytest.approx(value, abs=0.01)


def panel_with(*parts, width=20, height=10):
    """A panel with its rail through the middle, and the parts from its left edge."""
    with (
        BackPanel(width=width, height=height, margin=0, grid=0, brackets=False) as panel,
        dinrail(at=height / 2),
    ):
        for i, part in enumerate(parts):
            device(f"D{i}", part=part)
    return panel


def door_with(panel=None, depth=None, width=20, height=10, **devices):
    with Door(width=width, height=height, panel=panel, depth=depth) as door:
        for tag, (part, at) in devices.items():
            device(tag, part=part, at=at)
    return door.layout()


def texts(layout, level):
    return [f.text for f in layout.findings if f.level == level]


# ---- The room behind a device ----


# The CLICK keeps 2 in to the wall of the enclosure, and is 53.5 wide. So on a panel with no margin it
# is from 2 to 4.106 in. The SOLO is 48 wide, 0.945 in to each side of its center.


def test_a_deep_controller_hits_the_plc_in_a_shallow_box():
    # The CLICK is 80.8 deep on a rail of 7.5, and the SOLO reaches 80 in. That is 168.3, which is
    # 6.63 in.
    panel = panel_with("C0-10DD2E-D")
    solo = ("SL4848-RR-D", (3, 5))
    (error,) = texts(door_with(panel, 6, TC1=solo), "error")
    assert error == "TC1 hits D0 when the door closes. It needs 0.63 in more."
    layout = door_with(panel, 7, TC1=solo)
    assert not texts(layout, "error")
    near_it = layout.nearest(layout.door.devices[0])
    assert near_it.free == near(7 * 25.4 - 168.3)
    # The CLICK asks for 2 in to a device in the door.
    (less,) = [t for t in texts(layout, "info") if "makers" in t]
    assert "D0 has 0.37 of 2.00 in to TC1" in less


def test_a_device_beside_another_has_only_what_is_behind_it():
    # At 5.2 in, it starts at 4.255 in, past the CLICK.
    layout = door_with(panel_with("C0-10DD2E-D"), 6, TC1=("SL4848-RR-D", (5.2, 5)))
    assert not texts(layout, "error")
    near_it = layout.nearest(layout.door.devices[0])
    assert near_it.free == near(6 * 25.4 - 7.5 - 80)  # to the rail


def test_a_device_can_hit_the_bare_panel():
    # The SOLO is 80 deep, which is 3.15 in, and there is nothing at the top of the panel.
    solo = ("SL4848-RR-D", (10, 1.5))
    (error,) = texts(door_with(panel_with(), 3, TC1=solo), "error")
    assert error == "TC1 hits the back panel when the door closes. It needs 0.15 in more."
    layout = door_with(panel_with(), 4, TC1=solo)
    assert not layout.findings
    assert layout.nearest(layout.door.devices[0]).free == near(4 * 25.4 - 80)


def test_the_panel_is_centered_behind_the_door():
    # The panel starts 2 in from the left of a door of 24, so the CLICK is from 4 to 6.106 in.
    panel = panel_with("C0-10DD2E-D")
    for x, hits in ((3, False), (5, True), (7.1, False)):
        layout = door_with(panel, 6, width=24, height=14, TC1=("SL4848-RR-D", (x, 7)))
        assert bool(texts(layout, "error")) == hits


def test_the_height_of_the_rail_and_of_a_duct_count():
    panel = BackPanel(width=20, height=10, margin=0, grid=0)
    with panel:
        duct("1x3")
        with dinrail("35x15"):
            device("K1", part=Relay(width=2, height=2, center=1, depth=2))
    layout = door_with(panel, 6)
    free = {type(b.other.item).__name__: b.free for b in layout.behind if b.device is None}
    assert free["Duct"] == near(3 * 25.4)
    assert free["Device"] in (near(4 * 25.4 - 15), near(6 * 25.4 - 15 - 22.5))
    relay = next(b for b in layout.behind if getattr(b.other.item, "tag", "") == "K1")
    assert relay.free == near(4 * 25.4 - 15)


def test_a_part_on_the_panel_reaches_from_the_panel():
    with BackPanel(width=20, height=10, margin=0) as panel:
        device("T1", part=ScrewedDown(width=20, height=10, depth=4))
    layout = door_with(panel, 6, PB1=(PushButton(width=1, height=1, cutout=0.9, depth=1.5), (5, 5)))
    assert layout.nearest(layout.door.devices[0]).free == near(0.5 * 25.4)


def test_a_door_that_does_not_close():
    # 125 + 7.5 = 132.5, which is 5.22 in.
    (error,) = texts(door_with(panel_with("PSR-24-120-3"), 5), "error")
    assert error == (
        "The door doesn't close. D0 reaches 5.22 in from the panel, and the door is at 5.00 in."
    )


def test_a_device_over_a_part_that_already_hits_the_door_is_one_error():
    panel = panel_with("PSR-24-120-3")
    layout = door_with(panel, 5, PB1=("GCX1100", (1, 5)))
    assert len(texts(layout, "error")) == 1


def test_the_body_behind_a_button_is_larger_than_its_front():
    # The CLICK starts 44.3 above the rail, so at 82.7. The block of the button is 39.8 high, and
    # its front is 29.5: at 2.6 in, the front ends at 80.8 and the block at 85.9.
    layout = door_with(panel_with("C0-10DD2E-D"), 5, PB1=("GCX1100", (3, 2.6)))
    assert layout.nearest(layout.door.devices[0]).other.item.tag == "D0"


def test_what_the_maker_of_the_door_device_asks_for_counts_too():
    screen = Hmi(width=4, height=3, cutout=(3.5, 2.5), depth=1, gaps=Gaps(behind=2.5))
    layout = door_with(panel_with(Relay(**SIZE, depth=3)), 6, HMI1=(screen, (2, 5)))
    (less,) = [t for t in texts(layout, "info") if "makers" in t]
    assert "D0 has 1.70 of 2.50 in to HMI1" in less  # 6 - 3 - 7.5 mm - 1


def test_a_depth_that_nobody_gave_is_said_once():
    button = PushButton(width=1, height=1, cutout=0.9)
    panel = panel_with(Relay(**SIZE), Relay(**SIZE, depth=2))
    layout = door_with(panel, 6, PB1=("GCX1100", (0.75, 5)), PB2=(button, (10, 5)))
    assert "dinrail has no depth for PB2, D0, so check the room by hand." in texts(layout, "info")
    assert not texts(layout, "error")


def test_a_door_without_a_panel_has_no_room_to_check():
    layout = door_with(PB1=("GCX1100", (5, 5)))
    assert not layout.findings and not layout.behind


# ---- Places ----


@pytest.mark.parametrize(
    ("at", "error"),
    [
        ((0.5, 5), "PB1 is over the edge of the door."),  # its front is 1.16 wide
        ((5, 0.7), "PB1 is over the edge of the door."),  # its body is 1.57 high
        ((19.5, 5), "PB1 is over the edge of the door."),
        ((0.6, 5), None),
    ],
)
def test_a_device_has_to_be_in_the_door(at, error):
    assert texts(door_with(PB1=("GCX1100", at)), "error") == ([error] if error else [])


def test_devices_can_not_be_on_top_of_each_other():
    # Side by side, a body is 1.17 in wide. Above each other, it is 1.57 high.
    button = "GCX1100"
    for x, y, count in ((1.1, 0, 1), (1.2, 0, 0), (0, 1.5, 1), (0, 1.6, 0)):
        layout = door_with(PB1=(button, (5, 5)), PB2=(button, (5 + x, 5 + y)))
        assert texts(layout, "error") == ["PB2 and PB1 are on top of each other."] * count


def test_a_tag_is_used_once_on_the_panel_and_the_door():
    layout = door_with(panel_with(Relay(**SIZE, depth=1)), 6, D0=("GCX1100", (10, 5)))
    assert "D0 is used twice." in texts(layout, "error")


# A quarter-turn latch, 2 in from the edge of the door. It turns in 4 in, so past the edge if it is
# turned to it.
LATCH: Any = {"width": 1.2, "height": 1.2, "depth": 1.0, "body": (5, 5)}


def test_a_lock_can_reach_past_the_edge_and_nothing_can_be_on_it():
    lock = (Lock(**LATCH), (18, 5))  # its body is from 15.5 to 20.5, on a door of 20
    assert not door_with(LOCK1=lock).findings
    # The body of the button is 1.17 in wide, so it ends 0.587 from its center.
    assert not door_with(LOCK1=lock, PB1=("GCX1100", (14.9, 5))).findings
    layout = door_with(LOCK1=lock, PB1=("GCX1100", (15, 5)))
    assert texts(layout, "error") == ["PB1 and LOCK1 are on top of each other."]
    over = door_with(LOCK1=(Lock(**LATCH), (19.5, 5)))
    assert texts(over, "error") == ["LOCK1 is over the edge of the door."]


def test_a_lock_can_hit_what_is_on_the_panel():
    # The power supply is 132.5 deep with its rail, so 5.217 in. The lock needs 1 in more.
    layout = door_with(panel_with("PSR-24-120-3"), 6, LOCK1=(Lock(**LATCH), (2, 5)))
    assert texts(layout, "error") == ["LOCK1 hits D0 when the door closes. It needs 0.22 in more."]


def test_only_a_lock_that_you_add_is_in_the_lists_and_has_numbers():
    ours, theirs = Lock("CAM", **LATCH, cutout=0.75), Lock(**LATCH)
    layout = door_with(LOCK1=(ours, (17, 3)), LOCK2=(theirs, (16, 7)))
    assert [row[0] for row in cutouts(layout.door)] == ["tag", "LOCK1"]
    assert [row[0] for row in door_parts(layout.door)] == ["part", "CAM"]
    found = words(layout)
    assert "17" in found and "16" not in found
    assert len([s for s in shapes_of(layout) if s.style == "cutout"]) == 1
    assert "LOCK2" in found


def in_door(**options):
    with Door(width=20, height=20):
        device("X1", **options)


def on_panel(**options):
    with BackPanel(width=20, height=20), dinrail():
        device("X1", **options)


@pytest.mark.parametrize(
    ("make", "match"),
    [
        (lambda: in_door(part="GCX1100"), "needs a place"),
        (lambda: in_door(part="GCX1100", at=(5, 5), count=2), "a place of its own"),
        (lambda: in_door(part="C0-10DD2E-D", at=(5, 5)), "goes on the panel"),
        (lambda: in_door(part="NOPE", at=(5, 5)), "no size that dinrail knows"),
        (lambda: in_door(part="GCX1100", at=(-1, 5)), "can't be negative"),
        (lambda: on_panel(part="GCX1100"), "goes in a door"),
        (lambda: on_panel(part="C0-10DD2E-D", at=(5, 5)), "at= is for a device in a door"),
        (lambda: Door(width=20, height=20, depth=8), "the panel and the depth"),
        (lambda: Door(width=20, height=20, panel=panel_with()), "the panel and the depth"),
        (lambda: PushButton(width=1, height=1, cutout=0), "cutout must be more than 0"),
        (lambda: Lock(width=1, height=1, cutout=0), "cutout must be more than 0"),
        (lambda: Hmi(width=1, height=1, cutout=(1, -1)), "cutout must be more than 0"),
    ],
)
def test_a_value_with_no_meaning_says_what_is_wrong(make, match):
    with pytest.raises(LayoutError, match=match):
        make()


def test_only_a_device_goes_in_a_door():
    with pytest.raises(LayoutError, match="inside a `with BackPanel"), Door(width=9, height=9):
        duct("1x3")


# ---- The sheet and the lists ----


def shapes_of(layout):
    return scene_of_door(layout).shapes


def words(layout):
    return [s.text for s in shapes_of(layout) if isinstance(s, Text)]


def test_the_sheet_gives_the_center_and_the_size_of_each_cutout():
    layout = door_with(HMI1=("CM5-T4W", (10, 4.5)), PB1=("GCX1100", (3.25, 4.5)))
    found = words(layout)
    at = found.index("Cutout")
    assert found[at + 1 : at + 9] == [
        *("HMI1", "10", "4 1/2", "102.1 x 70.1 mm"),
        *("PB1", "3 1/4", "4 1/2", "22.5 mm round"),
    ]
    holes = [s for s in shapes_of(layout) if s.style == "cutout"]
    assert [type(s) for s in holes] == [Rect, Circle]
    assert holes[1].radius == near(11.25)
    assert "Behind the door" not in found


def test_equal_centers_share_a_number():
    layout = door_with(PB1=("GCX1100", (3, 4)), PB2=("GCX1100", (6, 4)), PB3=("GCX1100", (6, 7)))
    sizes = [s.text for s in shapes_of(layout) if isinstance(s, Text) and s.style == "size"]
    assert sorted(sizes) == ["0,0", "10 high", "20 wide", "3", "4", "6", "7"]


def test_the_sheet_says_what_a_device_hits():
    layout = door_with(panel_with("C0-10DD2E-D"), 6, TC1=("SL4848-RR-D", (3, 5)))
    found = words(layout)
    assert "DO NOT CUT. 1 error, listed at the right." in found
    at = found.index("Recommended")
    assert found[at + 1 : at + 6] == ["TC1", "3.15 in", "D0", "hits by 0.63 in", "2.00 in"]
    assert [s for s in shapes_of(layout) if isinstance(s, Rect) and s.mark == "error"]


def test_a_layout_with_room_has_no_banner():
    layout = door_with(panel_with("C0-10DD2E-D"), 9, TC1=("SL4848-RR-D", (3, 5)))
    assert not [s for s in shapes_of(layout) if "banner" in s.style]


def test_the_lists_are_written_as_csv(tmp_path):
    with Door(width=20, height=10) as door:
        device("PB1", part="GCX1100", at=(3, 4))
        device("PB2", part="GCX1100", at=(6.125, 4))
    door.save_lists(tmp_path / "door")
    holes = list(csv.reader((tmp_path / "door-cutouts.csv").open(encoding="utf-8")))
    assert holes[2] == ["PB2", "GCX1100", "6.125", "4", "round", "0.886", "0.886", "in"]
    parts = list(csv.reader((tmp_path / "door-parts.csv").open(encoding="utf-8")))
    assert parts[1] == ["GCX1100", "2", "Pushbutton, black, 1 NO", "PB1 PB2"]


def test_a_door_in_mm():
    with Door(width=400, height=300, units="mm") as door:
        device("PB1", part="GCX1100", at=(100, 50))
    assert door.devices[0].at == (100, 50)
    assert "100" in words(door.layout())


def test_every_door_part_has_a_cutout_that_its_front_covers():
    from dinrail.hardware import PARTS
    from dinrail.hardware.generic import InDoor

    found = [p for p in PARTS.values() if isinstance(p, InDoor)]
    assert found and not [p for p in found if isinstance(p, OnRail)]
    for part in found:
        assert part.cutout[0] < part.width and part.cutout[1] < part.height
        assert part.depth


def test_a_door_without_tables_is_only_the_drawing():
    layout = door_with(PB1=("GCX1100", (5, 5)))
    said = [s.text for s in scene_of_door(layout, tables=False).shapes if isinstance(s, Text)]
    assert {"PB1", "20 wide", "10 high", "Door"} <= set(said)
    assert not {"Seen from", "Parts", "Cutouts, by their centers"} & set(said)


def test_a_panel_that_is_larger_than_the_door_has_a_warning():
    assert texts(door_with(panel_with(width=20), depth=7, width=16), "warning")
    assert not texts(door_with(panel_with(width=20), depth=7, width=20), "warning")


@pytest.mark.parametrize("tables", [True, False])
def test_a_warning_is_on_the_drawing_of_the_door(tables):
    layout = door_with(panel_with(width=20), depth=7, width=16)
    said = [s.text for s in scene_of_door(layout, tables).shapes if isinstance(s, Text)]
    assert "CHECK WITH THE DESIGNER FIRST. 1 warning" in " ".join(said)
    assert ("Warnings" in said) is tables


@pytest.mark.parametrize("at", [{1, 2}, {1: 2, 3: 4}, "12", 5, (1, 2, 3)])
def test_a_place_in_the_door_is_a_pair(at):
    with pytest.raises(LayoutError, match="needs a place in the door"):
        door_with(PB1=("GCX1100", at))
