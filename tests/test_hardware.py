"""The types for parts of your own, and the parts that are written with them."""

import ast
from fractions import Fraction
from pathlib import Path
from typing import Any

import pytest

import dinrail.hardware.automationdirect as shop
from dinrail import BackPanel, LayoutError, bracket, device, dinrail, duct, row, spacer
from dinrail._draw import scene_of
from dinrail._lists import parts
from dinrail._looks import LOOKS, turned
from dinrail._scene import Circle, Line, Rect, Text
from dinrail._tree import Device
from dinrail.hardware import generic
from dinrail.hardware.generic import (
    Breaker,
    Contactor,
    Cover,
    Drive,
    EndBracket,
    Gaps,
    Needs,
    OnRail,
    Plc,
    PowerSupply,
    Relay,
    ScrewedDown,
    Terminal,
    Timer,
    Transformer,
)

SIZE: dict[str, Any] = {"width": 1, "height": 2, "center": 1}


def laid_out(*some, **options):
    with BackPanel(width=20, height=20, grid=0, **options) as panel, dinrail():
        for i, part in enumerate(some):
            device(f"D{i}", part=part)
    return panel.layout()


def spot(layout, tag):
    return next(p for p in layout.placed if getattr(p.item, "tag", None) == tag)


def rail_of(layout):
    return next(p.line for p in layout.placed if p.line is not None)


def words(layout):
    return [t.text for t in scene_of(layout).shapes if isinstance(t, Text)]


def test_center_is_from_the_top_down_to_the_middle_of_the_rail():
    layout = laid_out(Relay("A", width=1, height=3, center=1.25))
    assert rail_of(layout) - spot(layout, "D0").y == pytest.approx(1.25 * 25.4)
    assert spot(layout, "D0").height == pytest.approx(3 * 25.4)
    assert not [f for f in layout.findings if f.level != "info"]


def test_a_part_with_no_center_is_centered_and_the_sheet_says_so():
    layout = laid_out(Relay("A", width=1, height=3))
    assert rail_of(layout) - spot(layout, "D0").y == pytest.approx(1.5 * 25.4)
    (warning,) = [f for f in layout.findings if f.level == "warning"]
    assert "where the rail is on D0" in warning.text
    assert "where the rail is on D0" in " ".join(words(layout))


def test_a_part_keeps_its_own_unit_on_any_panel():
    inches = Relay("A", width=1, height=2, center=1, needs=Needs(above=1), gaps=Gaps(beside=0.5))
    mm = Relay(
        "A",
        units="mm",
        width=25.4,
        height=50.8,
        center=25.4,
        needs=Needs(above=25.4),
        gaps=Gaps(beside=12.7),
    )
    for part in (inches, mm):
        sizes = (part.width, part.above, part.below, part.needs.above, part.gaps.beside)
        assert sizes == pytest.approx((25.4, 25.4, 25.4, 25.4, 12.7))
    with BackPanel(width=500, height=500, units="mm") as panel, dinrail():
        device("K1", part=inches)
    assert spot(panel.layout(), "K1").width == pytest.approx(25.4)


def test_a_type_knows_how_its_parts_behave():
    assert Contactor(**SIZE).heat and not PowerSupply(**SIZE).heat
    assert not Relay(**SIZE).heat and Relay(**SIZE, heat=True).heat
    assert Transformer(width=1, height=1).heat and Drive(width=1, height=1).heat
    assert Terminal(**SIZE).terminal and EndBracket(**SIZE).bracket
    # Modules have no gap between them, whatever their maker asks for beside other parts.
    card = Plc(**SIZE, gaps=Gaps(beside=2))
    layout = laid_out(card, card, brackets=False)
    assert spot(layout, "D1").x - spot(layout, "D0").x == pytest.approx(25.4)


def test_a_type_of_your_own():
    class SafetyRelay(Relay):
        what = "Safety relay"

    layout = laid_out(SafetyRelay("T-1", width=1, height=2, center=1))
    assert ("T-1", 1, "Safety relay", "D0") in parts(layout)


def test_parts_with_no_number_yet_are_counted_by_what_they_are():
    layout = laid_out(Relay(**SIZE), Relay(**SIZE), Contactor(**SIZE))
    rows = parts(layout)
    assert ("", 2, "Relay", "D0 D1") in rows
    assert ("", 1, "Contactor", "D2") in rows
    assert "not chosen yet" in words(layout)


def test_a_relay_is_listed_with_its_socket():
    with BackPanel(width=20, height=20, brackets=False) as panel, dinrail():
        device("CR1", part="782-2C-24D")
        device("CR2", part="782-2C-120A")
        device("CR3", part=Relay("MINE", **SIZE, socket="BASE"), count=2)
        device("CR4", part="782-2C-SKT")  # the relay isn't chosen yet
    rows = parts(panel.layout())
    assert ("782-2C-24D", 1, "Ice cube relay, DPDT, 24 VDC", "CR1") in rows
    assert ("782-2C-120A", 1, "Ice cube relay, DPDT, 120 VAC", "CR2") in rows
    assert ("782-2C-SKT", 3, "Relay socket", "CR1 CR2 CR4") in rows
    assert ("BASE", 2, "Relay socket", "CR3") in rows


def test_a_cover_and_an_end_bracket_of_your_own():
    block = Terminal("TB", width=0.25, height=2, center=1, cover=Cover("END", 0.1))
    mine = EndBracket("EB", width=0.5, height=2, center=1)
    with BackPanel(width=20, height=20, brackets=mine) as panel, dinrail():
        device("TB1", part=block, count=4)
    layout = panel.layout()
    assert spot(layout, "TB1").width == pytest.approx((4 * 0.25 + 0.1) * 25.4)
    assert ("EB", 2, "End bracket", "") in parts(layout)
    with pytest.raises(LayoutError, match="an end bracket"):
        BackPanel(width=20, height=20, brackets=block)


def test_holes_are_in_the_unit_of_the_part():
    four = [(0.5, 0.5), (3, 0.5), (0.5, 3.5), (3, 3.5)]
    with BackPanel(width=20, height=20) as panel, row():
        device("T1", part=Transformer(width=3.5, height=4, holes=four, hole=(0.22, 0.4)))
        device("X1", part=ScrewedDown(width=2, height=2))
    texts = words(panel.layout())
    assert "2.5 in right and 3 in down" in texts
    assert "0.22 in wide, 0.4 in high" in texts
    assert "Mark the holes of X1 from the part itself." in texts


@pytest.mark.parametrize(
    ("make", "match"),
    [
        (lambda: Relay("A", width=1, height=2, center=3), "from 0 to 2, not 3"),
        (lambda: Relay("A", width=0, height=2), "width must be more than 0"),
        (lambda: Relay("A", width=1, height=2, units="cm"), "units must be"),  # ty: ignore
        (lambda: ScrewedDown("A", width=1, height=2, holes=[(3, 1)]), "not in the part"),
        (lambda: laid_out(Relay), "a part such as Relay"),
    ],
)
def test_a_size_with_no_meaning_says_what_is_wrong(make, match):
    with pytest.raises(LayoutError, match=match):
        make()


def test_our_parts_are_written_with_the_public_names_only():
    tree = ast.parse(Path(shop.__file__).read_text(encoding="utf-8"))
    used = [n for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
    names = {a.name for n in used if n.module == "generic" for a in n.names}
    assert {n.module for n in used} == {"__future__", "dataclasses", "generic"}
    assert names <= set(generic.__all__)
    assert not [p for p in shop.PARTS if isinstance(p, OnRail) and p.centered]


def test_the_example_of_the_readme_runs(tmp_path, monkeypatch):
    readme = (Path(__file__).parent.parent / "README.md").read_text(encoding="utf-8")
    code = readme.split("```python\n")[1].split("```")[0]
    monkeypatch.chdir(tmp_path)
    exec(compile(code, "readme.py", "exec"), {"__name__": "readme"})
    assert (tmp_path / "panel.svg").exists()


def test_a_duct_keeps_its_distance_to_a_part_of_your_own():
    with BackPanel(width=20, height=20, grid=0) as panel:
        duct("1x3")
        with dinrail():
            device("K1", part=Relay(width=1, height=3, center=1.25, gaps=Gaps(above=3, below=1)))
        duct("1x3")
    assert spot(panel.layout(), "K1").y == pytest.approx((1 + 1 + 3) * 25.4)


def looks_of(layout):
    return [s for s in scene_of(layout).shapes if s.style.startswith("look")]


@pytest.mark.parametrize("name", LOOKS)
@pytest.mark.parametrize("size", [(3.0, 60.0), (45.0, 80.0), (200.0, 30.0)])
@pytest.mark.parametrize("ways", [1, 3, 16])
def test_a_look_stays_in_its_part(name, size, ways):
    w, h = size
    shapes = LOOKS[name](w, h, ways)
    assert shapes
    for shape in shapes:
        for x, y in corners(shape):
            assert -1e-6 <= x <= w + 1e-6 and -1e-6 <= y <= h + 1e-6
        # Turned a quarter, the part is h wide and w high.
        for x, y in corners(turned(shape, 0, 0, h)):
            assert -1e-6 <= x <= h + 1e-6 and -1e-6 <= y <= w + 1e-6


def corners(shape):
    match shape:
        case Rect():
            assert shape.width > 0 and shape.height > 0
            return [(shape.x, shape.y), (shape.x + shape.width, shape.y + shape.height)]
        case Line():
            return list(shape.points)
        case Circle():
            r = shape.radius
            return [(shape.x - r, shape.y - r), (shape.x + r, shape.y + r)]


def test_the_poles_of_a_breaker_show():
    one, three = (looks_of(laid_out(Breaker(**SIZE, poles=n))) for n in (1, 3))
    assert len(three) == len(one) + 2


def test_a_look_can_be_another_or_none():
    assert not looks_of(laid_out(Relay(**SIZE, look="")))
    assert not looks_of(laid_out(OnRail(**SIZE)))
    timer = looks_of(laid_out(OnRail(**SIZE, look="timer")))
    assert timer == looks_of(laid_out(Timer(**SIZE)))
    with pytest.raises(LayoutError, match="look must be"):
        Relay(**SIZE, look="toaster")
    with pytest.raises(LayoutError, match="poles must be 1 or more"):
        Breaker(**SIZE, poles=0)


def test_every_type_but_a_bracket_has_a_look():
    types = [getattr(generic, name) for name in generic.__all__]
    plain = {t.__name__ for t in types if hasattr(t, "look") and not t.look}
    assert plain == {"OnRail", "ScrewedDown", "InDoor", "EndBracket"}


# ---- What a part needs beside it ----

# 10 mm on both sides. An end bracket KN-EB3 is 8.0 wide.
SAFETY = Relay(
    "SAFE-3",
    units="mm",
    width=22.5,
    height=99,
    center=45,
    needs=Needs(left=10, right=10, why="air"),
)


def ends_on(*items):
    """Where each device starts and ends on one rail, in mm. A number is a spacer, in inches."""
    with BackPanel(width=20, height=12, grid=0) as panel, dinrail():
        for i, item in enumerate(items):
            if item == "bracket":
                bracket()
            elif isinstance(item, int | float | None):
                spacer(item)
            else:
                device(f"D{i}", part=item)
    placed = [(p.item.tag, p) for p in panel.layout().placed if isinstance(p.item, Device)]
    start = placed[0][1].x
    return [(tag, near(p.x - start), near(p.x + p.width - start)) for tag, p in placed]


def near(value):
    return pytest.approx(value, abs=0.01)


def test_no_bracket_stands_in_the_space_that_a_part_needs():
    other = Relay(units="mm", width=20, height=99, center=45)
    # The neighbors have no bracket on the side of the safety relay, and it has none of its own.
    found = ends_on(other, SAFETY, other)
    assert found == [
        ("", 0, 8),
        ("D0", 8, 28),
        ("", 28, 36),
        ("D1", 46, 68.5),
        ("", 78.5, 86.5),
        ("D2", 86.5, 106.5),
        ("", 106.5, 114.5),
    ]


def test_a_bracket_by_hand_keeps_out_of_that_space_too():
    assert ends_on(SAFETY, "bracket", 1) == [("D0", 0, 22.5), ("", 32.5, 40.5)]
    # The spacer of 0.2 in is 5.08 of the 10 mm.
    assert ends_on("bracket", 0.2, SAFETY, 1) == [("", 0, 8), ("D2", 18, 40.5)]


def test_two_parts_that_need_space_share_it():
    # As with gaps, the larger of the two counts, not the sum.
    assert ends_on(SAFETY, SAFETY) == [("D0", 0, 22.5), ("D1", 32.5, 55)]


def test_a_gap_to_the_edge_counts_the_margin():
    # The supply asks for 3.15 in above it. Its top is 63.5 mm above the rail, and the rail is at
    # 5 in: that leaves 2.5 in to the edge of the panel, with the 1 in of the margin.
    with BackPanel(width=21, height=10) as panel, dinrail(at=5):
        device("PS1", part="PSR-24-120-3")
    layout = panel.layout()
    (warning,) = [f.text for f in layout.findings if f.level == "warning"]
    assert warning == (
        "PS1 has 2.50 in free above it, to the edge of the panel. "
        "By the maker's gap, it should have 3.15 in."
    )
    assert "of 3.15" in words(layout)


@pytest.mark.parametrize("bad", [float("nan"), "2", -1])
def test_a_gap_is_a_number(bad):
    with pytest.raises(LayoutError, match="above"):
        Relay("R", **SIZE, gaps=Gaps(above=bad))
    with pytest.raises(LayoutError, match="left"):
        Relay("R", **SIZE, needs=Needs(left=bad))


def test_a_size_is_a_number():
    with pytest.raises(LayoutError, match="width must be a number"):
        Relay("R", width="1", height=2)  # ty: ignore[invalid-argument-type]
    # A number of any kind is in the unit of the part.
    assert Relay("R", **SIZE, gaps=Gaps(above=Fraction(1, 2))).gaps.above == pytest.approx(12.7)  # ty: ignore[invalid-argument-type]
