"""The types for parts of your own, and the parts that are written with them."""

import ast
from pathlib import Path
from typing import Any

import pytest

import dinrail.hardware.automationdirect as shop
from dinrail import BackPanel, LayoutError, device, dinrail, duct, row
from dinrail._draw import scene_of
from dinrail._lists import parts
from dinrail._scene import Text
from dinrail.hardware import generic
from dinrail.hardware.generic import (
    Contactor,
    Cover,
    Drive,
    EndBracket,
    Gaps,
    Needs,
    OnRail,
    PlcModule,
    PowerSupply,
    Relay,
    ScrewedDown,
    TerminalBlock,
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
    assert Contactor(**SIZE).heat and PowerSupply(**SIZE).heat
    assert not Relay(**SIZE).heat and Relay(**SIZE, heat=True).heat
    assert Transformer(width=1, height=1).heat and Drive(width=1, height=1).heat
    assert TerminalBlock(**SIZE).terminal and EndBracket(**SIZE).bracket
    # Modules have no gap between them, whatever their maker asks for beside other parts.
    card = PlcModule(**SIZE, gaps=Gaps(beside=2))
    layout = laid_out(card, card, brackets=False)
    assert spot(layout, "D1").x - spot(layout, "D0").x == pytest.approx(25.4)


def test_a_type_of_your_own():
    class TimerRelay(Relay):
        what = "Timer relay"

    layout = laid_out(TimerRelay("T-1", width=1, height=2, center=1))
    assert ("T-1", 1, "Timer relay", "D0") in parts(layout)


def test_parts_with_no_number_yet_are_counted_by_what_they_are():
    layout = laid_out(Relay(**SIZE), Relay(**SIZE), Contactor(**SIZE))
    rows = parts(layout)
    assert ("", 2, "Relay", "D0 D1") in rows
    assert ("", 1, "Contactor", "D2") in rows
    assert "not chosen yet" in words(layout)


def test_a_cover_and_an_end_bracket_of_your_own():
    block = TerminalBlock("TB", width=0.25, height=2, center=1, cover=Cover("END", 0.1))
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
