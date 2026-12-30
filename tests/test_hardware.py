"""The types for parts of your own, and the parts that are written with them."""

import ast
from pathlib import Path
from typing import Any

import pytest

import dinrail.hardware.automationdirect as shop
from dinrail import BackPanel, LayoutError, device, dinrail, duct, row
from dinrail._draw import scene_of
from dinrail._lists import parts
from dinrail._looks import LOOKS, turned
from dinrail._scene import Circle, Line, Rect, Text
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
