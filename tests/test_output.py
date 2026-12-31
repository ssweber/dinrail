"""The dimensions and the lists of the example, against the hand calculation in test_layout.py."""

import runpy
from itertools import pairwise
from pathlib import Path
from xml.etree import ElementTree

import pytest

from dinrail import LayoutError, Subpanel, column, device, dinrail, duct, row, spacer
from dinrail._draw import scene_of, sizes_of
from dinrail._helvetica import width
from dinrail._lists import cut_of, cut_span, cuts, holes, number, parts
from dinrail._paper import text_box, wrap_bold
from dinrail._scene import MARKS, STYLES, Line, Rect, Text
from dinrail._svg import as_svg
from dinrail._tree import Device, Rail
from dinrail.hardware.generic import Relay

EXAMPLE = Path(__file__).parent.parent / "examples" / "tumbler.py"


@pytest.fixture(scope="module")
def panel():
    return runpy.run_path(str(EXAMPLE))["panel"]


def words(layout):
    root = ElementTree.fromstring(as_svg(scene_of(layout)))
    return [t.text for t in root.iter("{http://www.w3.org/2000/svg}text")]


def test_the_drawing_dimensions_each_centerline_from_the_corner(panel):
    texts = words(panel.layout())
    # Down and across. The line of each number runs to its duct or rail, so it needs no words.
    assert texts.count("1 3/4") == 2
    assert {"13 5/8", "26 1/4", "19 7/8", "8 1/4", "18 3/4", "23 1/8"} <= set(texts)
    # The length of each rail is along the rail, and the transformer is screwed on by its edges.
    assert {"12 3/4", "16 1/2", "25"} <= set(texts[: texts.index("Parts")])
    assert {"15 3/8", "5"} <= set(texts)
    # The line of each of the two ends at the corner of the transformer.
    layout = panel.layout()
    (t1,) = (p for p in layout.placed if isinstance(p.item, Device) and p.item.tag == "T1")
    ends = {s.points[1] for s in scene_of(layout).shapes if isinstance(s, Line) if s.style == "dim"}
    assert {(t1.x, t1.y)} <= ends


def test_the_cut_list_groups_equal_lengths(panel):
    # 16.625 between the ducts, and 3.75 less beside the transformer and its 1/2 to the duct. Both
    # are cut 1/8 short.
    # What runs from margin to margin touches nothing, so it isn't.
    assert cuts(panel.layout())[1:] == [
        ("duct", "1.5x3", "25", "in", 3),
        ("duct", "1.5x3", "16.5", "in", 3),
        ("rail", "35x7.5", "25", "in", 1),
        ("rail", "35x7.5", "16.5", "in", 1),
        ("rail", "35x7.5", "12.75", "in", 1),
    ]


def test_the_holes_are_centered_on_the_transformer(panel):
    # Its left edge is at 1 + 1.5 + 12.875 = 15.375, and it is 82.6 mm wide, so its center is at
    # 431.825 mm. Its row is from 2.5 to 12.875, so 7.6875 down. The slots are 66.8 x 63.5 mm apart.
    spots = {(r[2], r[3]) for r in holes(panel.layout())[1:]}
    assert spots == {(x, y) for x in ("15.686", "18.316") for y in ("6.438", "8.938")}


def test_the_parts_list_counts_terminals_and_joins_their_tags(panel):
    rows = parts(panel.layout())
    assert ("KN-T12GRY", 22, "Terminal block", "TB1 TB2 TB3") in rows
    starter = "Contactor, auxiliary block and overload"
    assert ("SC-E04P-24VAC+SZ-A11T+TK26E", 2, starter, "C1 C2") in rows
    # A cover for each of three groups. The brackets are 5 on the top rail, 4 on the lower one and 4
    # on the vertical one.
    assert ("KN-ECT6GRY", 3, "End cover", "") in rows
    assert ("KN-EB3", 13, "End bracket", "") in rows


def test_the_lists_are_written_as_csv(panel, tmp_path):
    panel.save_lists(tmp_path / "tumbler")
    names = sorted(p.name for p in tmp_path.iterdir())
    assert names == ["tumbler-cuts.csv", "tumbler-holes.csv", "tumbler-parts.csv"]
    text = (tmp_path / "tumbler-cuts.csv").read_text(encoding="utf-8")
    assert text.startswith("item,type,length,unit,count\nduct,1.5x3,25,in,3\n")


def test_a_shortened_duct_says_where_it_starts_and_how_long_it_is():
    with Subpanel("NP2424") as small:
        with row(grow=1):
            duct("1.5x3")
            spacer()
    layout = small.layout()
    # The bolts keep 1.38 free, so 1.5 at each end of 21.
    assert "1.5x3 x 18, starts at 1 1/2" in words(layout)
    assert cuts(layout)[1:] == [("duct", "1.5x3", "18", "in", 1)]
    assert ("NP2424", 1, "Subpanel", "") in parts(layout)


def test_a_panel_in_mm_is_dimensioned_in_mm():
    with Subpanel(width=530, height=530, units="mm") as metric:
        duct("40x60")
    layout = metric.layout()
    texts = words(layout)
    assert "45" in texts and "40x60 x 480" in texts and "530" in texts
    assert texts[texts.index("Sizes") + 1] == "mm"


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
    with Subpanel(width=20, height=20, **options) as panel:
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


@pytest.mark.parametrize("vertical", [False, True])
@pytest.mark.parametrize("open_end", ["start", "end"])
@pytest.mark.parametrize("grid", [0.125, 0.75])
def test_a_duct_with_one_open_end_butts_up_against_the_other_end(vertical, open_end, grid):
    across, along = (column, row) if vertical else (row, column)
    with Subpanel(width=20, height=20, margin=0, grid=grid) as panel, across(grow=1):
        if open_end == "start":
            spacer(3)
        else:
            duct("1.5x3")
        with along(grow=1):
            duct("1x3")
            spacer()
        if open_end == "end":
            spacer(3)
        else:
            duct("1.5x3")
    layout = panel.layout()
    wall, piece = sorted(layout.placed, key=lambda p: p.vertical == vertical)
    start, cut = cut_span(layout, piece)
    at, size = (wall.y, wall.height) if vertical else (wall.x, wall.width)
    if open_end == "end":
        assert start == pytest.approx(at + size)
    else:
        assert start + cut == pytest.approx(at)
    opening = piece.height if vertical else piece.width
    assert cut == pytest.approx(opening // (grid * 25.4) * grid * 25.4)
    assert "Fits in" not in words(layout)  # which tells people to center it


def test_dimensions_that_are_close_do_not_overlap():
    with Subpanel(width=20, height=20) as close:
        with row():
            with column(grow=1):
                duct("0.1x3")
                duct("0.1x3")
                with dinrail():
                    device("CB1", part="GMCB-3D-1")
    texts = [t for t in scene_of(close.layout()).shapes if isinstance(t, Text)]
    down = sorted(
        (t.y, t.size) for t in texts if t.anchor == "end" and t.style == "size" and t.text != "0,0"
    )
    assert len(down) == 3
    assert all(b - a >= size for (a, size), (b, _) in pairwise(down))


def test_the_drawing_marks_only_the_device_that_a_finding_is_about():
    with Subpanel(width=20, height=20) as panel, dinrail():
        for name in ("GMCB-3D-1", "NOPE", "GMCB-3D-1"):
            device(name, part=name)  # three devices from one line of the file
    svg = as_svg(scene_of(panel.layout()))
    # The tag of the first device is used twice, so the third is wrong too.
    assert svg.count('class="device error"') == 2


def test_a_finding_names_its_devices_and_its_clearances():
    with Subpanel(width=20, height=20, spacing="tight") as panel:
        duct("1x3")
        with dinrail():
            device("PWS1", part="PSR-24-120-3")
        duct("1x3")
    (found,) = [f for f in panel.layout().findings if f.clearances]
    assert {(c.device.tag, c.where) for c in found.clearances} == {
        ("PWS1", "above"),
        ("PWS1", "below"),
    }
    assert all(c.free < c.maker for c in found.clearances)


# ---- What the sheet says ----


def drawn(panel):
    """The texts of a sheet, and the styles of its shapes."""
    shapes = scene_of(panel.layout()).shapes
    return [t.text for t in shapes if isinstance(t, Text)], [s.style for s in shapes]


def test_a_layout_that_does_not_fit_says_so_and_has_nothing_to_build_from():
    with Subpanel(width=10, height=6) as low:
        duct("2x3")
        with dinrail():
            device("CB1", part="GMCB-3D-1")
        duct("2x3")
    texts, styles = drawn(low)
    # 2 margins, 2 ducts, and 1 above and below a breaker of 1.62 + 1.57, each on the grid.
    assert "DOES NOT FIT. DO NOT BUILD. It needs at least 10 x 11 1/4 in, and has 10 x 6." in texts
    assert not [t for t in texts if "cut" in t.lower() or t == "2x3 x 8"]
    assert "2x3" in texts
    assert "outside" in styles


LOW_ONE = "DESIGNER CHECK: 1 device has less space than recommended."


def test_an_error_and_a_warning_have_a_banner():
    for part, at, banner, style in (
        ("NOPE", None, "DO NOT BUILD. 1 error, listed at the right.", "error-banner"),
        ("PSR-24-120-3", 6, LOW_ONE, "warning-banner"),
    ):
        with Subpanel(width=20, height=20) as panel:
            duct("1x3")
            with dinrail(at=at):
                device("X1", part=part)
            duct("1x3")
        texts, styles = drawn(panel)
        assert banner in texts
        assert style in styles


def test_a_good_layout_has_no_banner(panel):
    assert not [s for s in drawn(panel)[1] if "banner" in s]


def test_a_tight_gap_shows_what_there_is_and_what_there_should_be():
    with Subpanel(width=20, height=20) as panel:
        duct("1x3")
        with dinrail(at=6):
            device("PWS1", part="PSR-24-120-3")
        duct("1x3")
    assert "of 3.15" in drawn(panel)[0]  # 80 mm


def test_gaps_that_are_small_by_choice_or_to_fit_have_a_table_and_no_banner():
    for height, spacing in ((20, "tight"), (12, "normal")):
        with Subpanel(width=20, height=height, spacing=spacing) as panel:
            duct("1x3")
            with dinrail():
                device("PWS1", part="PSR-24-120-3")
            duct("1x3")
        texts, styles = drawn(panel)
        assert "Less space than recommended" in texts
        assert not {"warning-banner", "error-banner", "low"} & set(styles)
        assert ("normal, smaller to fit" in texts) == (spacing == "normal")


# ---- The next sizes ----


def sizes(**options):
    with Subpanel(**options) as panel:
        duct("1x3")
        with dinrail():
            device("CB1", part="GMCB-3D-1")
        duct("1x3")
    return [t.text for t in sizes_of(panel.layout()).shapes if isinstance(t, Text)]


@pytest.mark.parametrize(
    ("options", "found"),
    [
        # A panel is 3 in smaller than its enclosure, both ways.
        ({"width": 13, "height": 17}, ["Enclosure 24 high, 16 wide", "Enclosure 30 high, 20 wide"]),
        ({"width": 17, "height": 13}, ["Enclosure 16 high, 24 wide", "Enclosure 20 high, 30 wide"]),
        ({"width": 10, "height": 6}, ["Enclosure 16 high, 16 wide", "Enclosure 20 high, 20 wide"]),
        # In mm it is 55 narrower and 25 lower.
        (
            {"width": 400, "height": 500, "units": "mm"},
            ["Enclosure 600 high, 500 wide", "Enclosure 800 high, 600 wide"],
        ),
        ({"width": 80, "height": 90}, []),
    ],
)
def test_the_next_two_common_sizes(options, found):
    texts = sizes(**options)
    assert [t for t in texts if t.startswith("Enclosure")] == found
    assert texts.count("CB1") == 1 + len(found)


def test_the_next_sizes_say_how_much_the_gaps_shrink():
    texts = sizes(width=17, height=10)
    # The breaker reaches 1.62 up and 1.57 down, and the ducts are 6 in apart. On the grid, its rail
    # is in the middle, so 3 - 1.62 is left above it.
    assert texts.count("Gaps down to 1 3/8 in") == 1
    assert texts.count("Recommended gaps") == 2


def test_a_cut_piece_is_drawn_at_its_length_in_the_middle_of_its_opening():
    with Subpanel(width=20, height=20) as panel:
        with row(grow=1):
            duct("1x3")
            with column(grow=1):
                duct("1x3")
            duct("1x3")
    ducts = [
        r for r in scene_of(panel.layout()).shapes if isinstance(r, Rect) and r.style == "duct"
    ]
    (across,) = [r for r in ducts if r.width > r.height]
    assert across.x == pytest.approx((2 + 1 / 16) * 25.4)
    assert across.width == pytest.approx(15.875 * 25.4)


def test_the_gaps_between_devices_are_dimensioned():
    with Subpanel(width=20, height=20) as panel, dinrail():
        device("CB1", part="GMCB-3D-1")
        device("CB2", part="GMCB-3D-1")
        spacer(1.25)
        device("CB3", part="GMCB-3D-1")
    sizes = [
        t.text for t in scene_of(panel.layout()).shapes if isinstance(t, Text) and t.style == "size"
    ]
    # From device to device: 1.25, and the bracket of 8 mm at both ends of it.
    assert sizes.count("1 7/8") == 1
    assert "0" not in sizes


def test_the_title_block_prints_what_is_stated():
    with Subpanel(width=20, height=20, title="Dryer", drawing="E-104", date="May 4") as panel:
        duct("1x3")
    texts, _ = drawn(panel)
    assert {"Dryer", "Drawing", "E-104", "Date", "May 4", "20 x 20 in"} <= set(texts)
    assert "Revision" not in texts


def test_slim_devices_side_by_side_keep_their_tags_apart():
    with Subpanel(width=20, height=20) as panel, dinrail():
        for i in range(3):
            device(f"K{i}", part="KPR-SCE-24VACDC-1")
    tags = [t for t in scene_of(panel.layout()).shapes if isinstance(t, Text) and t.style == "tag"]
    assert all(t.turned and t.size <= 6.0 for t in tags)  # they are 6 mm wide


def test_the_sheet_never_prints_a_folder():
    with Subpanel(width=20, height=20) as panel, dinrail():
        device("CB1", part="GMCB-3D-1")
        device("CB1", part="GMCB-3D-1")
    text = " ".join(drawn(panel)[0])
    assert "already placed at test_output.py:" in text
    assert str(Path(__file__).parent) not in text


# ---- More than one column, and notes that say what to do ----


def numbers(panel, left, right, *, down=False):
    """The ordinates in a band of the sheet, in inches: from the left, or `down` from the top."""
    texts = [t for t in scene_of(panel.layout()).shapes if isinstance(t, Text)]
    return {
        t.text
        for t in texts
        if t.style == "size" and not t.turned and t.text != "0,0"
        if left * 25.4 < (t.y if down else t.x) < right * 25.4
    }


def columns(*rails):
    """A panel with this many rails in each of its columns, with duct around them all."""
    with Subpanel(width=36, height=36) as panel, row(grow=1):
        duct("1x3")
        for count in rails:
            with column(grow=1):
                duct("1x3")
                for _ in range(count):
                    with dinrail(grow=1):
                        device("", part="GMCB-3D-1")
                    duct("1x3")
            duct("1x3")
    return panel


def test_one_column_has_all_its_numbers_at_the_left():
    # 34 in inside the margins, less 3 ducts, leaves two rows of 15.5.
    panel = columns(2)
    assert numbers(panel, -20, 0) == {"1 1/2", "9 3/4", "18", "26 1/4", "34 1/2"}
    assert not numbers(panel, 36, 45)


def test_the_right_column_has_its_numbers_at_the_right():
    panel = columns(2, 1)
    assert numbers(panel, -20, 0) == {"1 1/2", "9 3/4", "18", "26 1/4", "34 1/2"}
    # One rail between two ducts: in the middle, at 18.
    assert numbers(panel, 36, 40) >= {"1 1/2", "18", "34 1/2"}
    assert "9 3/4" not in numbers(panel, 36, 45)


def test_a_column_in_the_middle_has_its_numbers_at_its_own_start():
    panel = columns(1, 2, 1)
    layout = panel.layout()
    ducts = [
        p
        for p in layout.placed
        if not p.vertical and p.line is None and p.item.__class__.__name__ == "Duct"
    ]
    start = sorted({round(p.x / 25.4, 3) for p in ducts})[1]
    assert numbers(panel, start - 1, start) >= {"9 3/4", "26 1/4"}
    assert "9 3/4" not in numbers(panel, -20, 0) | numbers(panel, 36, 45)


def test_ducts_in_a_lower_row_have_their_numbers_at_the_bottom():
    with Subpanel(width=36, height=36) as panel:
        duct("1x3")
        for left in (10, 20):
            with row(grow=1):
                spacer(left)
                duct("1x3")
            duct("1x3")
    # The margin, the spacer and half the duct.
    assert "11 1/2" in numbers(panel, -20, 0, down=True)
    assert "21 1/2" in numbers(panel, 36, 45, down=True)
    assert "21 1/2" not in numbers(panel, -20, 0, down=True)


def test_the_cut_list_of_the_sheet_says_what_a_piece_fits_in(panel):
    texts, _ = drawn(panel)
    at = texts.index("FITS IN")
    rows = ["25", "3", "1.5x3 in duct", "16 1/2", "3", "1.5x3 in duct", "16 5/8", "25", "1"]
    assert texts[at + 1 :][: len(rows)] == rows


def test_the_space_that_a_part_needs_is_drawn_with_the_reason(panel):
    texts, styles = drawn(panel)
    assert "battery door" in " ".join(texts)
    assert styles.count("keep") == 3  # above the PLC, and above and below the ZIPLink


def test_the_notes_are_what_you_write_and_what_someone_has_to_do():
    with Subpanel(width=20, height=20, notes=["Leave the left duct open."]) as panel:
        duct("1x3")
    texts, _ = drawn(panel)
    notes = [t for t in texts[texts.index("Notes") + 1 :] if t != "-"]
    assert notes[0] == "Leave the left duct open."
    assert notes[1].startswith("Mark the panel's bolts first.")
    with Subpanel("NP2424") as known:
        duct("1x3")
    assert "Notes" not in drawn(known)[0]


def test_a_panel_of_your_own_can_have_bolts():
    with Subpanel(width=21, height=21, bolts=0.88) as panel, row(grow=1):
        duct("1.5x3")
        spacer()
    # The same as the NP2424, whose bolts dinrail knows.
    assert cuts(panel.layout())[1:] == [("duct", "1.5x3", "18", "in", 1)]
    assert "Notes" not in drawn(panel)[0]
    with pytest.raises(LayoutError, match="knows the bolts"):
        Subpanel("NP2424", bolts=1)


@pytest.mark.parametrize(
    ("inches", "text"), [(28.59, "28 9/16"), (3.0, "3"), (0.72, "3/4"), (26.96875, "27")]
)
def test_every_size_in_inches_is_a_fraction(inches, text):
    with Subpanel(width=20, height=20) as panel:
        pass
    assert number(panel.layout(), inches * 25.4) == text


def labeled(part, label, **options):
    with Subpanel(width=20, height=20) as panel, dinrail():
        device("X1", part=part, label=label, **options)
        device("X2", part="GMCB-3D-1")
    shapes = scene_of(panel.layout()).shapes
    return [t for t in shapes if isinstance(t, Text) and label in t.text]


def test_a_label_is_in_its_device():
    (text,) = labeled("GMCB-3D-1", "Pumps")
    assert not text.turned


def test_the_label_of_a_narrow_device_is_turned_like_its_tag():
    (text,) = labeled("C0-04THM", "Thermocouples")
    assert text.turned


def test_a_label_with_no_room_is_never_lost():
    (text,) = labeled("KPR-SCE-24VACDC-1", "A long name for one thin relay beside a breaker")
    assert text.text.startswith("X1: ")


def test_parts_in_a_row_share_the_number_of_their_top():
    drive = "SV2A-2075+SV2-CM-MODTCP"
    with Subpanel(width=40, height=20) as panel, row():
        for i in range(1, 4):
            device(f"DRV{i}", part=drive)
    # Three left edges, above the panel, and one top edge for all of them, at its side.
    assert len(numbers(panel, -20, 0, down=True)) == 3
    assert len(numbers(panel, -20, 0)) == 1


def test_the_length_of_a_rail_is_below_its_devices():
    with Subpanel(width=48, height=30) as panel, row(grow=1):
        for i in range(2):
            with column(grow=1):
                with dinrail(at=8 + i):
                    device(f"CB{i}", part="GMCB-3D-1")
                duct("1x3", at=20 + i)
    layout = panel.layout()
    cut = {number(layout, cut_of(layout, p)) for p in layout.placed if isinstance(p.item, Rail)}
    lengths = [t for t in scene_of(layout).shapes if isinstance(t, Text) and t.text in cut]
    lengths = [t for t in lengths if t.style == "size"]
    assert len(lengths) == 2
    for i, text in enumerate(sorted(lengths, key=lambda t: t.x)):
        assert (8 + i) * 25.4 + 39.8 < text.y < (12 + i) * 25.4


def test_equal_parts_have_equal_holes_on_the_sheet():
    drive = "SV2A-2075+SV2-CM-MODTCP"
    with Subpanel(width=40, height=20) as panel, row():
        for i in range(1, 5):
            device(f"DRV{i}", part=drive)
        device("T1", part="PH50MLI")
    texts = words(panel.layout())
    # The maker's own numbers: 44.5 - 8.2 across and 177.9 - 5.5 down.
    assert texts.count("36.3 mm left, 172.4 mm down") == 4
    assert "66.8 mm right and 63.5 mm down" in texts
    assert "HOLE IN THE PART" in texts


def test_the_arrows_of_a_gap_end_at_the_devices_and_miss_the_brackets():
    with Subpanel(width=20, height=20) as panel, dinrail():
        device("CB1", part="GMCB-3D-1")
        spacer(3)
        device("CB2", part="GMCB-3D-1")
    layout = panel.layout()
    spots = {p.item.tag: p for p in layout.placed if isinstance(p.item, Device)}
    top = min(p.y for p in layout.placed if isinstance(p.item, Device) and p.item.bracket)
    ends = {(spots["CB1"].x + spots["CB1"].width), spots["CB2"].x}
    (line,) = [
        s.points
        for s in scene_of(layout).shapes
        if isinstance(s, Line) and s.style == "dim" and {x for x, _ in s.points} == ends
    ]
    assert all(y < top for _, y in line)


def test_a_reason_to_keep_a_space_free_is_never_lost():
    with Subpanel(width=20, height=20, spacing="tight") as panel:
        duct("1x3")
        with dinrail():
            device("PLC1", part="C0-10DD2E-D")
        duct("1x3")
        spacer()
    assert "battery door" in " ".join(words(panel.layout()))


def test_less_space_than_recommended_is_a_table():
    with Subpanel(width=20, height=20, spacing="tight") as panel:
        duct("1x3")
        with dinrail():
            device("PWS1", part="PSR-24-120-3")
        duct("1x3")
        spacer()
    texts = words(panel.layout())
    at = texts.index("RECOMMENDED")
    assert texts[at + 2 : at + 4] == ["PWS1", "above"]
    assert texts[at + 5 : at + 7] == ["3.15 in", "its maker"]


@pytest.mark.parametrize(("options", "count"), [({"length": 16}, 1), ({"grow": 1}, 0)])
def test_a_rail_as_long_as_its_opening_is_a_warning(options, count):
    with Subpanel(width=20, height=20) as panel, row():
        duct("1x3")
        with dinrail(**options):
            device("CB1", part="GMCB-3D-1")
        duct("1x3")
    found = [f for f in panel.layout().findings if "and so is its opening" in f.text]
    assert len(found) == count


def test_the_white_behind_a_name_never_cuts_an_outline():
    with Subpanel(width=20, height=20) as panel, dinrail():
        device("K1", part=Relay(width=2, height=3, center=1.5, look=""))
        device("TB1", part="KN-T12GRY", count=6)
    layout = panel.layout()
    shapes = scene_of(layout).shapes
    spots = {p.item.tag: p for p in layout.placed if isinstance(p.item, Device)}
    masks = [s for s in shapes if isinstance(s, Rect) and s.style == "mask"]

    def on(tag):
        p = spots[tag]
        return [m for m in masks if p.y < m.y < p.y + p.height and p.x < m.x < p.x + p.width]

    for tag in ("K1", "TB1"):
        (mask,) = on(tag)
        assert mask.x + mask.width < spots[tag].x + spots[tag].width


def test_a_marked_outline_is_whole_beside_other_parts():
    with Subpanel(width=20, height=20) as panel:
        duct("1x3")
        with dinrail(at=5):  # too near to the duct
            device("PWS1", part="PSR-24-120-3")
            device("CB1", part="GMCB-3D-1")
    shapes = scene_of(panel.layout(), tables=False).shapes
    last = max(i for i, s in enumerate(shapes) if isinstance(s, Rect) and s.style == "device")
    marked = [i for i, s in enumerate(shapes) if isinstance(s, Rect) and s.style == "outline"]
    assert marked and min(marked) > last


def test_without_tables_only_the_panel_and_its_dimensions_are_left(panel):
    whole, alone = (scene_of(panel.layout(), tables) for tables in (True, False))
    texts = [s.text for s in alone.shapes if isinstance(s, Text)]
    assert "0,0" in texts
    assert not {"Parts", "Cut list", "Notes"} & set(texts)
    # The title goes below the panel, with the bar beside it. The rest is the same, shape for shape,
    # on a sheet that is smaller.
    below = 1.05 * panel.height
    title = next(s for s in alone.shapes if isinstance(s, Text) and s.style == "head")
    assert title.text == "Tumbler, example only"
    assert title.y > below
    rest = [
        s
        for s in alone.shapes[1:]
        if isinstance(s, Line) or isinstance(s, Rect | Text) and s.y < below
    ]
    assert len(rest) > 100
    assert set(rest) < set(whole.shapes)
    assert alone.width < whole.width


@pytest.mark.parametrize("width, height", [(8, 30), (12, 12), (30, 12)])
def test_a_drawing_alone_holds_all_its_texts_and_its_banner(width, height):
    with Subpanel(width=width, height=height) as panel, dinrail():
        device("X1", part="NOPE")
        device("PS1", part="PSR-24-120-3", count=3)
    scene = scene_of(panel.layout(), tables=False)
    texts = [s for s in scene.shapes if isinstance(s, Text)]
    said = " ".join(t.text for t in texts if t.style == "banner-text")
    assert "DO NOT BUILD" in said
    assert "at the right" not in said
    for t in texts:
        left, top, right, bottom = text_box(t)
        assert scene.x <= left
        assert right <= scene.x + scene.width
        assert scene.y <= top
        assert bottom <= scene.y + scene.height


def test_the_styles_of_an_svg_stay_inside_it(panel, tmp_path):
    panel.save(tmp_path / "p.svg")
    svg = (tmp_path / "p.svg").read_text(encoding="utf-8")
    rules = svg.split("<style>")[1].split("</style>")[0].splitlines()
    # Two drawings on one page can have other pens, so each has its own class: 711.2 / 62 = 11.471.
    assert 'class="dinrail dinrail-11-471"' in svg
    assert all(rule.startswith(".dinrail-11-471 ") for rule in rules)


@pytest.mark.parametrize("inches", [15, 28, 72])
def test_the_pens_and_the_texts_have_one_size_on_paper(inches):
    """What a print shows is the size in mm over the size of the panel."""
    with Subpanel(width=inches, height=inches) as panel:
        duct("1.5x3")
        with dinrail():
            device("CB1", part="GMCB-3D-1")
            spacer()
            device("CB2", part="GMCB-3D-1")
        duct("1.5x3")
    scene = scene_of(panel.layout(), tables=False)
    em = inches * 25.4 / 62
    assert STYLES["dim"].at(scene.em).width == pytest.approx(0.06 * em)
    texts = [t for t in scene.shapes if isinstance(t, Text)]
    assert {round(t.size / em, 3) for t in texts if t.style != "tag"} == {1, 0.909, 0.818}
    assert all(0.6 * em < t.size <= 1.8 * em + 1e-6 for t in texts)


def test_only_what_is_wrong_has_a_color(panel):
    def colors(scene):
        styles = {STYLES[s.style] for s in scene.shapes}
        styles |= {MARKS[s.mark] for s in scene.shapes if isinstance(s, Rect) and s.mark}
        used = {c.lstrip("#") for style in styles for c in (style.stroke, style.fill) if c}
        thirds = {c: {c[i : i + len(c) // 3] for i in range(0, len(c), len(c) // 3)} for c in used}
        return {c for c in used if len(thirds[c]) > 1}  # a gray has as much red, green and blue

    assert colors(scene_of(panel.layout())) == set()
    with Subpanel(width=16, height=20) as wrong, dinrail():
        device("X1", part="NOPE")
    assert colors(scene_of(wrong.layout())) == {"c00000"}


def test_an_svg_holds_no_character_that_xml_forbids():
    with Subpanel(width=20, height=20, title="Pump\x07 1") as panel:
        pass
    assert "Pump\ufffd 1" in words(panel.layout())


def test_a_long_title_stays_on_the_sheet():
    with Subpanel(width=20, height=20, title="Pump station number four, north side " * 3) as panel:
        pass
    scene = scene_of(panel.layout())
    lines = [s for s in scene.shapes if isinstance(s, Text) and s.style == "head" and s.size > 10]
    assert len(lines) > 1
    assert all(text_box(t)[2] <= scene.x + scene.width for t in lines)


@pytest.mark.parametrize("title", ["\n", "\t", "X" * 90])
def test_an_odd_title_is_drawn(title):
    with Subpanel(width=9, height=9, title=title) as panel:
        pass
    scene = scene_of(panel.layout())
    ends = [text_box(t)[2] for t in scene.shapes if isinstance(t, Text) and t.style == "head"]
    assert max(ends) <= scene.x + scene.width


def test_a_banner_stays_on_its_bar():
    for text in ("DESIGNER CHECK: 1 warning.", "W" * 40):
        for line in wrap_bold(text, 12):
            assert width(line, bold=True) <= 12
