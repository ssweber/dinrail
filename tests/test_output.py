"""The dimensions and the lists of the example, against the hand calculation in test_layout.py."""

import runpy
from pathlib import Path
from xml.etree import ElementTree

import pytest

from dinrail import BackPanel, column, device, dinrail, duct, row, spacer
from dinrail._lists import cuts, holes, parts
from dinrail._svg import draw

EXAMPLE = Path(__file__).parent.parent / "examples" / "tumbler.py"


@pytest.fixture(scope="module")
def panel():
    return runpy.run_path(str(EXAMPLE))["panel"]


def words(layout):
    root = ElementTree.fromstring(draw(layout))
    return [t.text for t in root.iter("{http://www.w3.org/2000/svg}text")]


def test_the_drawing_dimensions_each_centerline_from_the_corner(panel):
    texts = words(panel.layout())
    # Down: 44.45, then 207.0, 326.55, 478.65 and 641.35 mm.
    assert {"1.75 duct", "12.86 duct", "25.25 duct"} <= set(texts)
    assert "8.15 rail 35x7.5, 12.51 long" in texts
    assert "18.84 rail 35x7.5, 15.76 long" in texts
    # Across: the terminals' rail is 58.9 + 63.5 from the right edge.
    assert "22.18 rail 35x7.5, 25.00 long" in texts


def test_the_cut_list_groups_equal_lengths(panel):
    # 400.3 mm between the ducts, and 82.6 less beside the transformer.
    assert cuts(panel.layout())[1:] == [
        ("duct", "1.5x3", "25.00", "in", 3),
        ("duct", "1.5x3", "15.76", "in", 3),
        ("rail", "35x7.5", "25.00", "in", 1),
        ("rail", "35x7.5", "15.76", "in", 1),
        ("rail", "35x7.5", "12.51", "in", 1),
    ]


def test_the_holes_are_centered_on_the_transformer(panel):
    # Its center is at 422.5, 185.5 mm. The slots are 66.8 apart across and 63.5 down.
    spots = {(r[2], r[3]) for r in holes(panel.layout())[1:]}
    assert spots == {(x, y) for x in ("15.32", "17.95") for y in ("6.05", "8.55")}


def test_the_parts_list_counts_terminals_and_joins_their_tags(panel):
    rows = parts(panel.layout())
    assert ("KN-T12GRY", 22, "TB1 TB2 TB3") in rows
    assert ("SC-E04P-24VAC+SZ-A11T+TK26E", 2, "C1 C2") in rows


def test_the_lists_are_written_as_csv(panel, tmp_path):
    panel.save_lists(tmp_path / "tumbler")
    names = sorted(p.name for p in tmp_path.iterdir())
    assert names == ["tumbler-cuts.csv", "tumbler-holes.csv", "tumbler-parts.csv"]
    text = (tmp_path / "tumbler-cuts.csv").read_text(encoding="utf-8")
    assert text.startswith("item,type,length,unit,count\nduct,1.5x3,25.00,in,3\n")


def test_a_shortened_duct_says_where_it_starts_and_how_long_it_is():
    with BackPanel("NP2424") as small:
        with row(grow=1):
            duct("1.5x3")
            spacer()
    layout = small.layout()
    # 21.00 less 1.38 at each end.
    assert "1.5x3, 18.24 long, starts at 1.38" in words(layout)
    assert cuts(layout)[1:] == [("duct", "1.5x3", "18.24", "in", 1)]
    assert ("NP2424", 1, "back panel") in parts(layout)


def test_a_panel_in_mm_is_dimensioned_in_mm():
    with BackPanel(width=530, height=530, units="mm") as metric:
        duct("40x60")
    layout = metric.layout()
    texts = words(layout)
    assert "45.0 duct" in texts and "40x60, 480.0 long" in texts
    assert any(t and t.startswith("Dimensions in mm") for t in texts)


def test_dimensions_that_are_close_do_not_overlap():
    with BackPanel(width=20, height=20) as close:
        with row():
            with column(grow=1):
                duct("0.1x3")
                duct("0.1x3")
                with dinrail():
                    device("CB1", part="GMCB-3D-1")
    root = ElementTree.fromstring(draw(close.layout()))
    spots = sorted(
        float(t.attrib["y"])
        for t in root.iter("{http://www.w3.org/2000/svg}text")
        if float(t.attrib["x"]) < 0
    )
    assert len(spots) == 3
    assert all(b - a >= 6 for a, b in zip(spots, spots[1:], strict=False))
