"""The dimensions and the lists of the example, against the hand calculation in test_layout.py."""

import runpy
from pathlib import Path
from xml.etree import ElementTree

import pytest

from dinrail import BackPanel, column, device, dinrail, duct, row, spacer
from dinrail._draw import scene_of
from dinrail._lists import cuts, holes, parts
from dinrail._svg import as_svg

EXAMPLE = Path(__file__).parent.parent / "examples" / "tumbler.py"


@pytest.fixture(scope="module")
def panel():
    return runpy.run_path(str(EXAMPLE))["panel"]


def words(layout):
    root = ElementTree.fromstring(as_svg(scene_of(layout)))
    return [t.text for t in root.iter("{http://www.w3.org/2000/svg}text")]


def test_the_drawing_dimensions_each_centerline_from_the_corner(panel):
    texts = words(panel.layout())
    assert {"1 3/4 duct", "13 duct", "25 1/4 duct", "18 7/8 duct"} <= set(texts)
    assert "8 1/4 rail 35x7.5, cut 12 1/4" in texts
    assert "18 7/8 rail 35x7.5, cut 15 1/2" in texts
    assert "22 1/8 rail 35x7.5, cut 25" in texts


def test_the_cut_list_groups_equal_lengths(panel):
    # 15.625 between the ducts, and 3.25 less beside the transformer. Both are cut 1/8 short.
    # What runs from margin to margin touches nothing, so it isn't.
    assert cuts(panel.layout())[1:] == [
        ("duct", "1.5x3", "25", "in", 3),
        ("duct", "1.5x3", "15.5", "in", 3),
        ("rail", "35x7.5", "25", "in", 1),
        ("rail", "35x7.5", "15.5", "in", 1),
        ("rail", "35x7.5", "12.25", "in", 1),
    ]


def test_the_holes_are_centered_on_the_transformer(panel):
    # Its left edge is at 1 + 1.5 + 12.375 = 14.875, and it is 82.6 mm wide, so its center is at
    # 419.125 mm. Its row is from 2.5 to 12.25, so 7.375 down. The slots are 66.8 x 63.5 mm apart.
    spots = {(r[2], r[3]) for r in holes(panel.layout())[1:]}
    assert spots == {(x, y) for x in ("15.186", "17.816") for y in ("6.125", "8.625")}


def test_the_parts_list_counts_terminals_and_joins_their_tags(panel):
    rows = parts(panel.layout())
    assert ("KN-T12GRY", 22, "TB1 TB2 TB3") in rows
    assert ("SC-E04P-24VAC+SZ-A11T+TK26E", 2, "C1 C2") in rows


def test_the_lists_are_written_as_csv(panel, tmp_path):
    panel.save_lists(tmp_path / "tumbler")
    names = sorted(p.name for p in tmp_path.iterdir())
    assert names == ["tumbler-cuts.csv", "tumbler-holes.csv", "tumbler-parts.csv"]
    text = (tmp_path / "tumbler-cuts.csv").read_text(encoding="utf-8")
    assert text.startswith("item,type,length,unit,count\nduct,1.5x3,25,in,3\n")


def test_a_shortened_duct_says_where_it_starts_and_how_long_it_is():
    with BackPanel("NP2424") as small:
        with row(grow=1):
            duct("1.5x3")
            spacer()
    layout = small.layout()
    # The bolts keep 1.38 free, so 1.5 at each end of 21.
    assert "1.5x3, cut 18, starts at 1 1/2" in words(layout)
    assert cuts(layout)[1:] == [("duct", "1.5x3", "18", "in", 1)]
    assert ("NP2424", 1, "back panel") in parts(layout)


def test_a_panel_in_mm_is_dimensioned_in_mm():
    with BackPanel(width=530, height=530, units="mm") as metric:
        duct("40x60")
    layout = metric.layout()
    texts = words(layout)
    assert "45 duct" in texts and "40x60, cut 480" in texts
    assert any(t and t.startswith("Dimensions in mm") for t in texts)


@pytest.mark.parametrize(
    ("options", "cut"),
    [
        ({}, "15.875"),  # 18 - 2 ducts of 1 = 16, less 1/8
        ({"cut_short": 0}, "16"),
        ({"cut_short": 0.1, "grid": 0}, "15.9"),
        ({"cut_short": 0.1, "grid": 0.25}, "15.75"),
    ],
)
def test_what_fits_between_two_ducts_is_cut_short(options, cut):
    with BackPanel(width=20, height=20, **options) as panel:
        with row(grow=1):
            duct("1x3")
            with column():
                duct("1x3")
                with dinrail():
                    device("CB1", part="GMCB-3D-1")
                with dinrail(length=11):
                    device("CB2", part="GMCB-3D-1")
            duct("1x3")
    lengths = [r[2] for r in cuts(panel.layout())[1:]]
    assert lengths == ["18", cut, cut, "11"]  # a stated length is what you get


def test_dimensions_that_are_close_do_not_overlap():
    with BackPanel(width=20, height=20) as close:
        with row():
            with column(grow=1):
                duct("0.1x3")
                duct("0.1x3")
                with dinrail():
                    device("CB1", part="GMCB-3D-1")
    root = ElementTree.fromstring(as_svg(scene_of(close.layout())))
    spots = sorted(
        float(t.attrib["y"])
        for t in root.iter("{http://www.w3.org/2000/svg}text")
        if float(t.attrib["x"]) < 0
    )
    assert len(spots) == 3
    assert all(b - a >= 6 for a, b in zip(spots, spots[1:], strict=False))


def test_the_drawing_marks_only_the_device_that_a_finding_is_about():
    with BackPanel(width=20, height=20) as panel, dinrail():
        for name in ("GMCB-3D-1", "NOPE", "GMCB-3D-1"):
            device(name, part=name)  # three devices from one line of the file
    svg = as_svg(scene_of(panel.layout()))
    # The tag of the first device is used twice, so the third is wrong too.
    assert svg.count('class="device wrong"') == 2


def test_a_finding_names_its_devices_and_its_clearances():
    with BackPanel(width=20, height=20, spacing="tight") as panel:
        duct("1x3")
        with dinrail():
            device("PWS1", part="PSR-24-120-3")
        duct("1x3")
    (found,) = [f for f in panel.layout().findings if f.level == "warning"]
    assert {(c.device.tag, c.where) for c in found.clearances} == {
        ("PWS1", "above"),
        ("PWS1", "below"),
    }
    assert all(c.free < c.maker for c in found.clearances)
