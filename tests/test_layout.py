"""The layout against sizes worked out by hand from the makers' numbers, in mm."""

import runpy
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

import pytest

from dinrail import (
    BackPanel,
    LayoutError,
    Spacing,
    bracket,
    column,
    device,
    dinrail,
    duct,
    row,
    spacer,
)
from dinrail.hardware.generic import Breaker, Drive, Gaps, Needs, Relay

EXAMPLE = Path(__file__).parent.parent / "examples" / "tumbler.py"
STARTER = "SC-E04P-24VAC+SZ-A11T+TK26E"
MARGIN = 25.4
DUCT = 38.1
BRACKET = 8  # wide, and one stands at each end of a group of devices


def near(value):
    return pytest.approx(value, abs=0.01)


def placed(layout, tag):
    return next(p for p in layout.placed if getattr(p.item, "tag", None) == tag)


def lines(layout):
    return [p.line for p in layout.placed if p.line is not None]


def ducts(layout):
    return [p for p in layout.placed if type(p.item).__name__ == "Duct"]


def texts(layout, level):
    return [f.text for f in layout.findings if f.level == level]


@pytest.fixture(scope="module")
def tumbler():
    return runpy.run_path(str(EXAMPLE))["panel"].layout()


# ---- The answer key ----
#
# Each room is in mm from the makers' numbers, then in inches, up to the next 1/8.
#
# Row 1. Above: the PSR reaches 63.5 and asks for 80, so 143.5 = 5.65, up to 5.75.
#        Below: the CLICK reaches 85 - 44.3 = 40.7 and asks for 76.2 to duct, so 116.9 = 4.602, up
#        to 4.625. T1 is 135.1 high and has 50.8 on both sides, which is 236.7 = 9.32, less than
#        the 10.375 of the rail.
# Row 2. Above: R4 reaches 49.3 and has the shop's 50.8, so 100.1 = 3.94, up to 4.
#        Below: the overload reaches 80.6 and has 50.8 too, so 131.4 = 5.17, up to 5.25.
# Down:  3 ducts of 1.5 + 10.375 + 9.25 = 24.125. The panel has 27 - 2 = 25.
#        Half of the 0.875 that is left goes above the rail of row 2, down to the grid: 0.375.
#
# Terminals. Left: 23.4 + 38.1 = 61.5 = 2.42, up to 2.5. Right: 20.8 + 38.1 = 58.9 = 2.32, up to 2.375.
# Across: 26 - 3 ducts of 1.5 - 4.875 = 16.625 for the two rows. In row 1, T1 is 82.6 wide and has 1/2
#         to the duct: 95.3 = 3.75, which leaves 12.875 for the rail. On it are TB1 with its cover,
#         31.3, CB1, 54.4, PWS1, 38, PLC1, 53.5, AI2, 27, and 4 brackets of 8 before the end of AI2,
#         so 236.2.


def inches(*values):
    return [near(v * 25.4) for v in values]


def test_rails_are_where_the_hand_calculation_puts_them(tumbler):
    assert lines(tumbler) == inches(
        1 + 1.5 + 5.75,
        1 + 1.5 + 10.375 + 1.5 + 0.375 + 4,
        28 - 1 - 1.5 - 2.375,
    )


def test_ducts_are_where_the_hand_calculation_puts_them(tumbler):
    across = sorted(p.y for p in ducts(tumbler) if not p.vertical)
    assert across == inches(1, 1 + 1.5 + 10.375, 27 - 1 - 1.5)


def test_the_transformer_keeps_its_heat_away_from_the_plc(tumbler):
    card, transformer = placed(tumbler, "AI2"), placed(tumbler, "T1")
    gap = transformer.x - (card.x + card.width)
    assert gap == near(12.875 * 25.4 - 236.2)
    assert gap > 76.2


def test_a_power_supply_can_stand_beside_a_plc(tumbler):
    # The PSR asks for 5, and a bracket is in there.
    supply, plc = placed(tumbler, "PWS1"), placed(tumbler, "PLC1")
    assert plc.x - (supply.x + supply.width) == near(BRACKET)


@pytest.mark.parametrize("part", ["C0-00AC", "C0-01AC"])
def test_a_supply_of_the_click_clips_onto_it(part):
    with BackPanel(width=20, height=20, grid=0) as panel, dinrail():
        device("PS1", part=part)
        device("PLC1", part="C0-10DD2E-D")
    layout = panel.layout()
    supply, plc = placed(layout, "PS1"), placed(layout, "PLC1")
    assert plc.x == near(supply.x + 34.9)
    assert supply.y == near(plc.y + 0.1)


def test_devices_hang_from_the_line(tumbler):
    line = lines(tumbler)[1]
    starter = placed(tumbler, "C1")
    assert line - starter.y == near(44.5)
    assert starter.y + starter.height - line == near(80.6)


def test_the_example_has_no_warnings(tumbler):
    assert not texts(tumbler, "error") + texts(tumbler, "warning")


def changed(old, new):
    """The layout of the example after an edit to its file."""
    source = EXAMPLE.read_text(encoding="utf-8")
    assert source.count(old) == 1
    scope: dict[str, Any] = {"__name__": "example"}
    exec(compile(source.replace(old, new), "example.py", "exec"), scope)
    return scope["panel"].layout()


def test_a_panel_that_is_too_small_says_what_it_needs():
    layout = changed("BackPanel(width=28, height=27", 'BackPanel("NP2424"')
    (error,) = texts(layout, "error")
    # The smallest gaps are those of the tight spacing, below.
    assert "at least 26.50 x 21.13 in, and this one is 21.00 x 21.00 in" in error
    assert "takes 7.25 in, mostly for C1" in error
    # In a square one of 24 in, it has 21 x 21. The next one that is wide enough has 27.
    assert "fits is 27 x 27 in, in an enclosure 30 high and 30 wide" in error


def spots(layout):
    return {p.item.tag: (p.x, p.y) for p in layout.placed if hasattr(p.item, "tag")}


def test_a_device_added_in_free_space_moves_nothing(tumbler):
    relays = 'device("R5-8", part="RS4N-DE")'
    after = spots(changed(relays, relays + '; device("CB2", part="GMCB-3D-1")'))
    assert after.pop("CB2")
    assert after == spots(tumbler)


# ---- Spacing ----
#
# Tight has 25.4 above and below every part. In inches, up to the next 1/8:
# Row 1: T1 needs 135.1 + 50.8 = 185.9 = 7.32, so 7.375. The PSR needs 3.5 + 3.5.
# Row 2: R4 reaches 49.3, so 74.7 = 2.94, so 3. The overload reaches 80.6, so 106.0 = 4.17, so 4.25.
# Down:   4.5 + 7.375 + 7.25 + 2 = 21.125.
# Terminals: 23.4 + 25.4 = 1.92, so 2, and 20.8 + 25.4 = 1.82, so 1.875.
# Across: 4.5 + 3.875 + 16.125 + 2 = 26.5. The heat gap to T1 stays.


def test_tight_spacing_saves_room_and_lists_what_it_goes_under():
    size = "BackPanel(width=28, height=27"
    layout = changed(size, 'BackPanel(width=10, height=10, spacing="tight"')
    assert "at least 26.50 x 21.13 in" in texts(layout, "error")[0]
    layout = changed(size, 'BackPanel(width=27, height=21.5, spacing="tight"')
    (less,) = [t for t in texts(layout, "info") if "smaller than" in t]
    # Half of the 0.125 that is left is less than a step of the grid, so the rail stays.
    # The rail is 3.625 below the duct, half of the row of T1 on the grid, and the CLICK reaches 44.3.
    assert "PLC1 has 1.88 of 3.00 in above it" in less
    assert "CB1" not in less
    assert not texts(layout, "error") + texts(layout, "warning")


# ---- A panel that is too small for the recommended gaps ----


def one_supply(height, **options):
    with BackPanel(width=20, height=height, grid=0, **options) as panel:
        duct("1x3")
        with dinrail():
            device("PWS1", part="PSR-24-120-3")
        duct("1x3")
    return panel.layout()


def test_the_largest_gaps_give_way_first():
    # The PSR is 124 high, and asks for 80 above it and 40 below. With 2 in of margins and 2 of
    # ducts, 12.5 in leaves 91.9 for both gaps. So the one below keeps its 40, and the one above has
    # 51.9, which is 50.8 on the steps of 1/16 in.
    layout = one_supply(12.5)
    supply, (first, second) = placed(layout, "PWS1"), ducts(layout)
    assert supply.y - first.y - first.height == near(50.8)
    assert second.y - supply.y - supply.height == near(40)
    (less,) = [t for t in texts(layout, "info") if "To fit this panel" in t]
    assert "above it" in less and "below it" not in less
    assert not texts(layout, "error") + texts(layout, "warning")


def test_the_gaps_never_shrink_below_the_tight_spacing():
    # 4 in for margins and ducts, 124 mm for the PSR, and 1 in above and below it: 10.882.
    assert not texts(one_supply(10.9), "error")
    (error,) = texts(one_supply(10.8), "error")
    assert "at least 20.00 x 10.88 in" in error
    assert lines(one_supply(10.8)) == lines(one_supply(10.8, spacing="tight"))


def test_gaps_stay_when_smaller_ones_do_not_help():
    # The panel is too narrow for the breakers, which touch.
    with BackPanel(width=5, height=20, grid=0) as panel, dinrail():
        for i in range(3):
            device(f"CB{i}", part="GMCB-3D-1")
    layout = panel.layout()
    assert texts(layout, "error") and not layout.shrunk


def test_a_panel_that_is_large_enough_keeps_the_recommended_gaps():
    layout = one_supply(13.7)
    supply = placed(layout, "PWS1")
    assert supply.y - 2 * 25.4 == near(80)
    assert not [t for t in texts(layout, "info") if "smaller" in t]


def test_what_a_part_needs_does_not_shrink():
    # The battery door of the CLICK needs 1.5 in: 4 + 85 mm + 1.5 + 1 = 9.846.
    def layout(height):
        with BackPanel(width=20, height=height, grid=0) as panel:
            duct("1x3")
            with dinrail():
                device("PLC1", part="C0-10DD2E-D")
            duct("1x3")
        return panel.layout()

    assert not texts(layout(9.9), "error")
    assert "at least 20.00 x 9.85 in" in texts(layout(9.8), "error")[0]


def test_only_the_direction_that_is_too_small_shrinks():
    # The panel is low, and wide enough for the terminals to keep their 1.5 in to the ducts.
    with BackPanel(width=20, height=10.9, grid=0) as panel, row(grow=1):
        with column():
            duct("1x3")
            with dinrail():
                device("PWS1", part="PSR-24-120-3")
            duct("1x3")
        duct("1x3")
        with dinrail(vertical=True):
            device("TB1", part="KN-T12GRY")
        duct("1x3")
    layout = panel.layout()
    terminal, last = placed(layout, "TB1"), ducts(layout)[-1]
    assert last.x - terminal.x - terminal.width == near(38.1)


def test_a_rail_can_have_its_own_spacing():
    with BackPanel(width=20, height=20, grid=0, spacing="tight") as panel:
        duct("1x3")
        with dinrail():
            device("CB1", part="GMCB-3D-1")
        duct("1x3")
        with dinrail(spacing="normal"):
            device("CB2", part="GMCB-3D-1")
    first, second = lines(panel.layout())
    assert first == near(MARGIN + 25.4 + 25.4 + 41.2)
    assert second == near(first + 39.8 + 25.4 + 25.4 + 50.8 + 41.2)


def test_a_shop_can_have_its_own_spacing_and_keep_the_makers():
    with BackPanel(width=20, height=20, grid=0, spacing=Spacing(duct=0.5, terminals=0.25)) as panel:
        for i, part in enumerate(["GMCB-3D-1", "KN-T12GRY", "C0-10DD2E-D"]):
            duct("1x3")
            with dinrail():
                device(f"X{i}", part=part)
    layout = panel.layout()
    ends = [p.y + p.height for p in ducts(layout)]
    breaker, terminal, plc = (placed(layout, f"X{i}") for i in range(3))
    assert breaker.y - ends[0] == near(12.7)
    assert terminal.y - ends[1] == near(6.35)
    assert plc.y - ends[2] == near(76.2)


def test_no_spacing_goes_under_what_a_part_needs():
    with BackPanel(width=20, height=20, grid=0, spacing=Spacing(0, 0, makers=False)) as panel:
        duct("1x3")
        with dinrail():
            device("ZL1", part="ZL-RTB20")
        duct("1x3")
    layout = panel.layout()
    above, below = ducts(layout)
    module = placed(layout, "ZL1")
    assert module.y - (above.y + above.height) == near(19.0)
    assert below.y - (module.y + module.height) == near(12.7)


def test_a_pin_that_takes_what_a_part_needs_is_an_error():
    with BackPanel(width=20, height=20, grid=0) as panel:
        duct("1x3")
        with dinrail(at=4):
            device("ZL1", part="ZL-RTB20")
    # 101.6 down to the line, less 50.8 for the margin and the duct, less the 43.3 of the module.
    assert texts(panel.layout(), "error") == [
        "ZL1 has 0.30 in free above it, and its cable and wires can't do with less than 0.75 in."
    ]


def test_space_that_nobody_measured_is_mentioned():
    needs = Needs(unmeasured="its lid lifts up")
    breaker = Breaker("MINE", width=2, height=3, center=1.5, needs=needs)
    with BackPanel(width=20, height=20, grid=0) as panel:
        with dinrail():
            device("X1", part=breaker)
    note = "Check X1 by hand: its lid lifts up, and its size isn't known."
    assert note in texts(panel.layout(), "info")


# ---- Rules ----


def test_a_tall_device_with_a_small_gap_can_lose_to_a_short_one_with_a_large_gap():
    with BackPanel(width=20, height=20, grid=0) as panel:
        duct("1x3")
        with dinrail():
            device("CB1", part="GMCB-3D-1")  # 41.2 + 50.8 = 92.0
            device("PLC1", part="C0-10DD2E-D")  # 44.4 + 76.2 = 120.6
    assert lines(panel.layout()) == [near(MARGIN + 25.4 + 120.6)]


def test_two_rails_without_a_duct_count_the_gap_once():
    with BackPanel(width=20, height=20, grid=0) as panel:
        for i in range(2):
            with dinrail():
                device(f"CB{i}", part="GMCB-3D-1")
    first, second = lines(panel.layout())
    assert second - first == near(39.8 + 50.8 + 41.2)


def test_grow_shares_the_room_on_both_sides_of_the_rail():
    with BackPanel(width=20, height=20, grid=0) as panel:
        duct("1x3")
        with dinrail(grow=1):
            device("CB1", part="GMCB-3D-1")
        duct("1x3")
    spare = 508 - 2 * MARGIN - 2 * 25.4 - (41.2 + 39.8 + 2 * 50.8)
    assert lines(panel.layout()) == [near(MARGIN + 25.4 + 41.2 + 50.8 + spare / 2)]


def test_a_spacer_on_a_rail_pushes_the_next_device_to_the_end():
    with BackPanel(width=20, height=20, grid=0) as panel:
        with dinrail():
            device("CB1", part="GMCB-3D-1")
            spacer()
            device("CB2", part="GMCB-3D-1")
    last = placed(panel.layout(), "CB2")
    assert last.x + last.width == near(508 - MARGIN - BRACKET)


def test_a_rail_fills_unless_it_has_a_length():
    with BackPanel(width=20, height=20, grid=0) as panel:
        with dinrail():
            device("CB1", part="GMCB-3D-1")
        with dinrail(length=11):
            device("CB2", part="GMCB-3D-1")
    rails = [p.width for p in panel.layout().placed if p.line is not None]
    assert rails == [near(508 - 2 * MARGIN), near(11 * 25.4)]


def test_a_rail_that_is_too_short_is_an_error():
    with BackPanel(width=20, height=20, grid=0) as panel:
        with dinrail(length=4):
            device("CB1", part="GMCB-3D-1")
            device("CB2", part="GMCB-3D-1")
    assert texts(panel.layout(), "error") == [
        "The rail is 4.00 in long, and its devices need 4.91 in."  # 2 x 54.4 + 2 x 8
    ]


def test_a_vertical_rail_makes_a_quarter_turn_clockwise():
    with BackPanel(width=20, height=20, grid=0) as panel:
        with row():
            duct("1x3")
            with dinrail(vertical=True):
                device("CB1", part="GMCB-3D-1")
                device("CB2", part="GMCB-3D-1")
    layout = panel.layout()
    first, second = placed(layout, "CB1"), placed(layout, "CB2")
    line = MARGIN + 25.4 + 50.8 + 39.8
    assert lines(layout) == [near(line)]
    assert (first.y, second.y) == (near(MARGIN + BRACKET), near(MARGIN + BRACKET + 54.4))
    assert first.x + first.width - line == near(41.2)  # the top of the breaker faces right


def test_a_pinned_rail_stays_and_the_room_goes_above_it():
    with BackPanel(width=20, height=30, grid=0) as panel:
        duct("1x3")
        with dinrail(at=7):
            device("CB1", part="GMCB-3D-1")
        duct("1x3")
        with dinrail(at=18.25):
            device("CB2", part="GMCB-3D-1")
    layout = panel.layout()
    assert lines(layout) == [near(7 * 25.4), near(18.25 * 25.4)]
    assert not texts(layout, "warning")


def test_a_pinned_rail_that_costs_a_gap_warns_with_both_numbers():
    with BackPanel(width=20, height=20, grid=0) as panel:
        duct("1x3")
        with dinrail(at=4):
            device("PWS1", part="PSR-24-120-3")
    layout = panel.layout()
    assert lines(layout) == [near(4 * 25.4)]
    assert texts(layout, "error") == ["PWS1 reaches 0.50 in into what is next to it."]

    with BackPanel(width=20, height=20, grid=0) as panel:
        duct("1x3")
        with dinrail(at=6):
            device("PWS1", part="PSR-24-120-3")
    assert texts(panel.layout(), "warning") == [
        "PWS1 has 1.50 in free above it. By the maker's gap, it should have 3.15 in."
    ]


def test_a_panel_in_mm_has_a_margin_in_mm():
    with BackPanel(width=530, height=530, units="mm") as panel:
        duct("40x60")
    (only,) = ducts(panel.layout())
    assert (only.x, only.y, only.width, only.height) == (near(25), near(25), near(480), near(40))


# ---- The grid ----


@pytest.mark.parametrize(("units", "step"), [("in", 25.4 / 8), ("mm", 1.0)])
def test_rails_and_ducts_land_on_the_grid(units, step):
    size = "1.5x3" if units == "in" else "40x60"
    side = 25 if units == "in" else 635
    with BackPanel(width=side, height=side, units=units) as panel:
        duct(size)
        with dinrail(grow=1):
            device("PWS1", part="PSR-24-120-3")
        duct(size)
        with dinrail(grow=2):
            device("CB1", part="GMCB-3D-1")
        duct(size)
    layout = panel.layout()
    spots = [*lines(layout), *(p.y for p in ducts(layout))]
    assert len(spots) == 5
    assert all(abs(s / step - round(s / step)) < 1e-6 for s in spots)
    assert ducts(layout)[-1].y + ducts(layout)[-1].height == near(panel.height - panel.margin)


def test_the_grid_never_takes_from_a_gap():
    with BackPanel(width=20, height=20, grid=0.5) as panel:
        duct("1x3")
        with dinrail():
            device("CB1", part="GMCB-3D-1")
        duct("1x3")
    layout = panel.layout()
    above, below = ducts(layout)
    breaker = placed(layout, "CB1")
    assert breaker.y - (above.y + above.height) >= 50.8
    assert below.y - (breaker.y + breaker.height) >= 50.8
    assert lines(layout) == inches(1 + 1 + 4)  # 41.2 + 50.8 = 92.0 = 3.62, up to 4


# ---- Bolts ----


def test_a_duct_stops_short_of_the_bolts():
    with BackPanel("NP2424") as panel:
        with row(grow=1):
            duct("1.5x3")
            spacer()
            duct("1.5x3")
    layout = panel.layout()
    for side in ducts(layout):
        # Bolts at 0.88 from the edge, and 0.5 kept free around each: 1.38, so 1.5.
        assert side.y == near(1.5 * 25.4)
        assert side.height == near((21 - 2 * 1.5) * 25.4)
    assert not layout.findings


def test_a_rail_on_a_bolt_is_an_error():
    with BackPanel("NP2424", margin=0) as panel:
        with dinrail(at=1):
            pass
    assert texts(panel.layout(), "error") == [
        "The rail covers the panel's bolt 0.88 in from the left and 0.88 in from the top.",
        "The rail covers the panel's bolt 20.12 in from the left and 0.88 in from the top.",
    ]


# ---- Findings and errors ----


def test_wrong_devices_are_found_and_still_drawn():
    with BackPanel(width=20, height=20) as panel:
        with dinrail():
            device("X1", part="NOT-A-PART")
            device("T1", part="PH50MLI")
            device("CB1", part="GMCB-3D-1")
            device("CB1", part="GMCB-3D-1")
        device("CB2", part="GMCB-3D-1")
    layout = panel.layout()
    unknown, transformer, twice, loose = texts(layout, "error")
    assert "no size for the part 'NOT-A-PART'" in unknown
    assert "T1 (PH50MLI) doesn't clip onto a rail" in transformer
    assert "CB1 is already placed at" in twice
    assert "CB2 (GMCB-3D-1) clips onto a rail" in loose
    assert sum(bool(getattr(p.item, "tag", "")) for p in layout.placed) == 5


def test_a_finding_names_the_line_of_the_layout_file():
    with BackPanel(width=20, height=20) as panel:
        with dinrail():
            device("X1")
    (finding,) = panel.layout().findings
    assert finding.site.file == __file__
    assert (
        'device("X1")'
        in Path(__file__).read_text(encoding="utf-8").splitlines()[finding.site.line - 1]
    )


@pytest.mark.parametrize(
    "call",
    [
        lambda: duct("wide"),
        lambda: duct("0x3"),
        lambda: dinrail("32x15"),
        lambda: dinrail(length=0),
        lambda: device("X1", count=0),
        lambda: BackPanel(width=1, height=1),
        lambda: row(grow=-1),
        lambda: dinrail(spacing="cozy"),
        lambda: dinrail(spacing=Spacing(-1, 1)),
    ],
)
def test_a_value_without_a_meaning_is_refused(call):
    with BackPanel(width=20, height=20):
        with pytest.raises(LayoutError):
            call()


def test_calls_outside_a_panel_are_refused():
    with pytest.raises(LayoutError, match="with BackPanel"):
        duct("1x3")
    with pytest.raises(LayoutError, match="doesn't know the back panel"):
        BackPanel("NP0000")


def test_an_error_in_a_layout_file_closes_its_blocks():
    with pytest.raises(ZeroDivisionError):
        with BackPanel(width=20, height=20):
            with row():
                _ = 1 / 0
    with BackPanel(width=20, height=20):
        pass


# ---- The drawing ----


def test_the_drawing_is_full_size_and_always_the_same(tumbler, tmp_path, capsys):
    path = tmp_path / "panel.svg"
    tumbler.panel.save(path)
    once = path.read_bytes()
    tumbler.panel.save(path)
    assert path.read_bytes() == once
    assert "info: These have no maker's gap" in capsys.readouterr().err
    root = ElementTree.fromstring(once)
    width = float(root.attrib["width"].removesuffix("mm"))
    assert width == near(float(root.attrib["viewBox"].split()[2]))
    words = {t.text for t in root.iter("{http://www.w3.org/2000/svg}text")}
    assert {"CB1", "PLC1", "TB3 (6)", "R5-8"} <= words


# ---- End brackets, end covers and room for a screwdriver ----


def tags_of(panel):
    (rail,) = [p.item for p in panel.layout().placed if p.line is not None]
    return [d.tag or "|" for d in rail.devices]


def test_brackets_go_beside_a_space_and_where_you_put_them():
    with BackPanel(width=20, height=20) as panel, dinrail():
        device("CB1", part="GMCB-3D-1")
        bracket()
        device("TB1", part="KN-T12GRY", count=4)
        device("TB2", part="KN-T12GRY", count=2)  # touches TB1
        spacer(1)
        device("TB3", part="KN-T12GRY")
    assert tags_of(panel) == ["|", "CB1", "|", "TB1", "TB2", "|", "|", "TB3", "|"]
    layout = panel.layout()
    # 25.4 margin, the breaker of 54.4 and a bracket of 8 on both sides of it.
    assert placed(layout, "TB1").x == near(25.4 + 8 + 54.4 + 8)
    # Each group has a cover of 1.3, also where two of them touch.
    assert placed(layout, "TB1").width == near(4 * 5 + 1.3)
    assert placed(layout, "TB2").x == near(25.4 + 8 + 54.4 + 8 + 4 * 5 + 1.3)
    # The spacer of 1 in is between the brackets.
    after = placed(layout, "TB2").x + 2 * 5 + 1.3
    assert placed(layout, "TB3").x == near(after + 8 + 25.4 + 8)


def test_a_bracket_that_you_place_yourself_is_not_doubled():
    with BackPanel(width=20, height=20) as panel, dinrail():
        device("EB1", part="KN-EB3")
        device("TB1", part="KN-T12GRY", count=4)
        device("EB2", part="KN-EB3")
    assert tags_of(panel) == ["EB1", "TB1", "EB2"]


def fitted(*parts, **options):
    """What is on a rail with these parts, where a number is a spacer and "|" a bracket."""
    with BackPanel(width=36, height=20, **options) as panel, dinrail():
        for i, part in enumerate(parts):
            if part == "|":
                bracket()
            elif isinstance(part, int):
                spacer(part)
            else:
                device(f"D{i}", part=part)
    return panel


CLICK, CARD, BREAKER, SUPPLY = "C0-10DD2E-D", "C0-04THM", "GMCB-3D-1", "PSR-24-120-3"


@pytest.mark.parametrize(
    ("parts", "tags"),
    [
        ((CLICK, CARD, CARD), ["|", "D0", "D1", "D2", "|"]),  # they lock together, but can slide
        ((BREAKER, BREAKER), ["|", "D0", "D1", "|"]),
        (("KPR-SCE-24VACDC-1", "RS4N-DE"), ["|", "D0", "D1", "|"]),
        (("RS4N-DE", CLICK, CARD), ["|", "D0", "D1", "D2", "|"]),  # they touch
        (("KN-T12GRY", BREAKER), ["|", "D0", "D1", "|"]),  # and so do terminals
        ((BREAKER, 2, BREAKER), ["|", "D0", "|", "|", "D2", "|"]),
        ((BREAKER, "|", BREAKER), ["|", "D0", "|", "D2", "|"]),
        ((BREAKER, "|", "|", BREAKER), ["|", "D0", "|", "|", "D3", "|"]),  # as a wider space
        (("|", BREAKER, "|", 2, BREAKER), ["|", "D1", "|", "|", "D4", "|"]),  # yours isn't doubled
        ((BREAKER, SUPPLY), ["|", "D0", "|", "D1", "|"]),  # the maker asks for 5 mm
        ((SUPPLY, STARTER), ["|", "D0", "|", "|", "D1", "|"]),  # and for 25 mm to a hot part
    ],
)
def test_brackets_hold_what_could_slide(parts, tags):
    assert tags_of(fitted(*parts)) == tags


def between(panel, a, b):
    first, second = (placed(panel.layout(), tag) for tag in (a, b))
    return second.x - first.x - first.width


def test_a_bracket_fills_the_gap_that_a_maker_asks_for():
    assert between(fitted(BREAKER, SUPPLY), "D0", "D1") == near(8)  # 5 asked
    assert between(fitted(BREAKER, SUPPLY, brackets=False), "D0", "D1") == near(5)


def test_a_bracket_does_not_hide_a_hot_neighbor():
    for parts, last in ((SUPPLY, STARTER), "D1"), ((SUPPLY, "|", STARTER), "D2"):
        assert between(fitted(*parts), "D0", last) == near(25)


def test_a_bracket_belongs_on_a_rail():
    with pytest.raises(LayoutError, match="clips onto a rail"):
        with BackPanel(width=20, height=20):
            bracket()


def test_end_brackets_can_be_left_out():
    with BackPanel(width=20, height=20, brackets=False) as panel, dinrail():
        device("TB1", part="KN-T12GRY", count=4)
    assert tags_of(panel) == ["TB1"]


def test_a_bracket_asks_for_no_space_above_or_below():
    def height(brackets):
        with BackPanel(width=20, height=20, brackets=brackets) as panel:
            duct("1x3")
            with dinrail():
                device("TB1", part="KN-T12GRY", count=4)
            duct("1x3")
        return lines(panel.layout())

    assert height(True) == height(False)


@pytest.mark.parametrize(
    ("spacing", "gap"), [("normal", 0.5), ("tight", 0.5), (Spacing(2, 1, beside=1), 1)]
)
def test_a_screwed_down_part_keeps_room_to_the_duct_beside_it(spacing, gap):
    with BackPanel(width=20, height=20, spacing=spacing, grid=0) as panel:
        with row(grow=1):
            with dinrail():
                device("CB1", part="GMCB-3D-1")
            device("T1", part="PH50MLI")
            duct("1x3")
    t1 = placed(panel.layout(), "T1")
    assert t1.x + t1.width == near((20 - 1 - 1 - gap) * 25.4)


# ---- Pinned ducts ----


def test_a_duct_can_be_pinned_by_its_centerline():
    with BackPanel(width=20, height=30) as panel:
        duct("1x3")
        with dinrail(at=7):
            device("CB1", part="GMCB-3D-1")
        duct("2x3", at=12.25)
        with dinrail(grow=1):
            device("CB2", part="GMCB-3D-1")
        duct("1x3", at=24)
    layout = panel.layout()
    assert [(p.y + p.height / 2) / 25.4 for p in ducts(layout)] == [
        near(1.5),
        near(12.25),
        near(24),
    ]
    assert lines(layout)[0] == near(7 * 25.4)
    # The other rail is between the ducts, from 13.25 to 23.5. Its halves need 3.625 each on the
    # grid, and what is left is shared, 1.5 on each side.
    assert lines(layout)[1] == near((13.25 + 3.625 + 1.5) * 25.4)
    assert not texts(layout, "warning") + texts(layout, "error")


def test_free_space_before_a_pinned_duct_belongs_to_the_rail():
    with BackPanel(width=20, height=30) as panel:
        duct("1x3")
        with dinrail(at=8):
            device("CB1", part="GMCB-3D-1")
        duct("1x3", at=20)
    layout = panel.layout()
    (below,) = [c for c in layout.clearances if c.device.tag == "CB1" and c.side == "below"]
    assert below.free == near((19.5 - 8) * 25.4 - 39.8)


def test_a_pinned_duct_squeezes_the_rail_before_it_and_says_so():
    with BackPanel(width=20, height=30) as panel:
        duct("1x3")
        with dinrail():
            device("CB1", part="GMCB-3D-1")
        duct("1x3", at=8)
    layout = panel.layout()
    assert (ducts(layout)[1].y + 12.7) / 25.4 == near(8)
    # 5.5 between the ducts, and the breaker takes 3.19 of them. The shop wants 2 on both sides.
    assert len(texts(layout, "warning")) == 2


def test_ducts_that_are_pinned_on_top_of_each_other_are_an_error():
    with BackPanel(width=20, height=30) as panel:
        duct("2x3", at=5)
        duct("2x3", at=6.5)
    (error,) = texts(panel.layout(), "error")
    assert (
        error == "The duct at 6.5 is 0.50 in too close to what is before it. It fits at 7 or more."
    )


def test_a_duct_in_a_row_is_pinned_from_the_left():
    with BackPanel(width=30, height=20) as panel, row(grow=1):
        duct("1x3")
        with dinrail():
            device("CB1", part="GMCB-3D-1")
        duct("1x3", at=16)
        with dinrail():
            device("CB2", part="GMCB-3D-1")
    layout = panel.layout()
    assert (ducts(layout)[1].x + 12.7) / 25.4 == near(16)
    rails = [p for p in layout.placed if p.line is not None]
    assert rails[0].x + rails[0].width == near(15.5 * 25.4)
    assert rails[1].x == near(16.5 * 25.4)


def test_a_rail_can_leave_out_its_brackets_or_ask_for_them():
    for panel_has, rail_has, tags in (
        (True, False, ["D0"]),
        (False, True, ["|", "D0", "|"]),
        (True, None, ["|", "D0", "|"]),
        (False, None, ["D0"]),
    ):
        with BackPanel(width=20, height=20, brackets=panel_has) as panel:
            with dinrail(brackets=rail_has):
                device("D0", part=BREAKER)
        assert tags_of(panel) == tags


def test_a_bracket_by_hand_stays_on_a_rail_without_the_others():
    with BackPanel(width=20, height=20) as panel, dinrail(brackets=False):
        device("D0", part=BREAKER)
        bracket()
    assert tags_of(panel) == ["D0", "|"]


def test_spacers_put_groups_at_the_left_in_the_middle_and_at_the_right():
    with BackPanel(width=20, height=20, grid=0) as panel, dinrail():
        device("A", part=BREAKER)
        spacer()
        device("B", part=BREAKER)
        spacer()
        device("C", part=BREAKER)
    first, middle, last = (placed(panel.layout(), tag) for tag in "ABC")
    assert first.x == near(MARGIN + BRACKET)
    assert middle.x + middle.width / 2 == near(254)
    assert last.x + last.width == near(508 - MARGIN - BRACKET)


# ---- The parts of the AMC demo ----

DRIVE = "SV2A-2075+SV2-CM-MODTCP"


def test_modules_that_lock_together_have_no_gap_and_no_bracket():
    # The maker asks for 2 in beside them, and means other parts.
    panel = fitted("P1-RX", "P1-15CDD2", "P1-4ADL2DAL-1", "PS-AMC4")
    assert tags_of(panel) == ["|", "D0", "D1", "D2", "|", "|", "D3", "|"]
    assert between(panel, "D0", "D1") == near(0)
    assert between(panel, "D2", "D3") == near(50.8)


def test_a_part_on_the_panel_keeps_its_makers_gaps():
    with BackPanel(width=40, height=30, grid=0) as panel:
        duct("1x3")
        with row():
            duct("1x3")
            device("DRV1", part=DRIVE)
            device("DRV2", part=DRIVE)
        duct("1x3")
    layout = panel.layout()
    left = ducts(layout)[1]
    first, second = placed(layout, "DRV1"), placed(layout, "DRV2")
    assert first.x - left.x - left.width == near(50)
    assert second.x - first.x - first.width == near(20)
    assert first.y - ducts(layout)[0].y - 25.4 >= 100 - 0.01


def test_a_tight_spacing_says_what_a_part_on_the_panel_loses():
    with BackPanel(width=40, height=30, spacing="tight") as panel:
        duct("1x3")
        with row():
            duct("1x3")
            device("DRV1", part=DRIVE)
            spacer(4)
            device("DRV2", part=DRIVE)
            spacer()
        duct("1x3")
    (warning,) = [t for t in texts(panel.layout(), "info") if "smaller than" in t]
    # 4 in above, 3.15 below and 1.97 to a duct. The spacer keeps DRV2 far enough from DRV1.
    assert "of 3.94 in above it" in warning
    assert "of 1.97 in to the left of it" in warning
    assert warning.count("to the") == 1


def test_the_end_bracket_can_be_another_one():
    panel = fitted(BREAKER, "|", BREAKER, brackets="DN-EB35")
    (rail,) = [p.item for p in panel.layout().placed if p.line is not None]
    assert [d.name for d in rail.devices if d.bracket] == ["DN-EB35"] * 3
    with pytest.raises(LayoutError, match="an end bracket"):
        BackPanel(width=20, height=20, brackets=BREAKER)


def test_the_amc_example_has_no_errors():
    path = Path(__file__).parents[1] / "examples" / "amc.py"
    layout = runpy.run_path(str(path))["panel"].layout()
    assert not texts(layout, "error")
    # Their drawing has 21 end brackets too.
    assert sum(getattr(p.item, "bracket", False) is True for p in layout.placed) == 21
    # The bracket between the switch and the safety modules, and the 2.00 in beside MC1.
    assert between_in(layout, "NET1", "SC1") == near(9)
    assert between_in(layout, "SC1-N2", "MC1") == near(50.8)


def between_in(layout, a, b):
    first, second = placed(layout, a), placed(layout, b)
    return second.x - first.x - first.width


# ---- What lies over something else ----


def errors_of(panel):
    return [f.text for f in panel.layout().findings if f.level == "error"]


def test_a_rail_that_reaches_into_a_pinned_one_is_an_error():
    # The first rail gets no more than what is above the pin. A part of 1.5 + 1.5 has its rail at
    # 1 + 1.5 or lower, so it ends at 4 or lower. The pinned one starts at 5 - 1.5 = 3.5.
    part = Relay(width=1, height=3, center=1.5)
    with BackPanel(width=12, height=20) as panel:
        with dinrail():
            device("A", part=part)
        with dinrail(at=5):
            device("B", part=part)
    assert errors_of(panel) == [
        "A and B are on top of each other. The rail at 5 is pinned there.",
    ]


def test_a_vertical_rail_that_reaches_into_a_pinned_one_is_an_error():
    # Five parts of 1 in end at 1 + 5 or lower. The pinned rail has its part from 3.5 to 6.5.
    part = Relay(width=1, height=3, center=1.5)
    with BackPanel(width=5, height=20) as panel:
        with dinrail(vertical=True):
            device("A", part=part, count=5)
        with dinrail(at=5):
            device("B", part=part)
    assert "A and B are on top of each other. The rail at 5 is pinned there." in errors_of(panel)


def test_what_a_gap_already_says_is_not_said_twice():
    part = Relay(width=1, height=3, center=1.5)
    with BackPanel(width=12, height=20) as panel:
        with dinrail(at=5):
            device("A", part=part)
        duct("1x3", at=6)
    errors = errors_of(panel)  # the part ends at 6.5, and the duct starts at 5.5
    assert "A reaches 1.00 in into what is next to it." in errors
    assert not [e for e in errors if "on top of" in e]


def test_a_rail_pinned_at_the_edge_is_an_error():
    # 35 mm wide, so half of it is outside.
    with BackPanel(width=12, height=20) as panel, dinrail(vertical=True, at=12):
        pass
    assert errors_of(panel) == ["The rail at 12 is over the edge of the panel."]


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), "20", True])
def test_what_is_not_a_number_is_said_at_its_line(bad):
    with pytest.raises(LayoutError, match="width must be a number"):
        BackPanel(width=bad, height=20)
    with (
        pytest.raises(LayoutError, match="at must be a number"),
        BackPanel(width=20, height=20),
        dinrail(at=bad),
    ):
        pass


def test_a_count_is_a_whole_number():
    with (
        pytest.raises(LayoutError, match="count must be a whole number"),
        BackPanel(width=20, height=20),
        dinrail(),
    ):
        device("TB1", part="KN-T12GRY", count=2.5)  # ty: ignore[invalid-argument-type]


# ---- The distance between two rails, when one is pinned ----

TWO: Any = {"width": 2, "height": 3, "center": 1.5, "gaps": Gaps(above=2, below=2)}


def warnings_of(panel):
    return [f.text for f in panel.layout().findings if f.level == "warning"]


def test_a_pin_that_takes_the_gap_of_the_rail_before_it_is_said():
    # A is 2 from the edge, with the margin of 1 in it, so it ends at 2 + 3 = 5. B starts at
    # 7.5 - 1.5 = 6. That leaves 1 of the 2.
    with BackPanel(width=12, height=30, spacing="normal") as panel:
        with dinrail():
            device("A", part=Relay(**TWO))
        with dinrail(at=7.5):
            device("B", part=Relay(**TWO))
    a, b = (p for p in panel.layout().placed if getattr(p.item, "tag", None))
    assert (b.y - a.y - a.height) / 25.4 == pytest.approx(1.0, abs=0.01)
    assert warnings_of(panel) == [
        "A has 1.00 in free below it. By the maker's gap, it should have 2.00 in.",
    ]


def test_two_pins_give_the_real_distance_and_what_each_part_needs():
    # A ends at 3.5 + 1.5 = 5, and B starts at 6.6 - 1.5 = 5.1.
    with BackPanel(width=12, height=20) as panel:
        with dinrail(at=3.5):
            device("A", part=Relay(**TWO))
        with dinrail(at=6.6):
            device("B", part=Relay(**TWO, needs=Needs(above=1, why="its plug")))
    assert any(text.startswith("A has 0.10 in free below it") for text in warnings_of(panel))
    assert errors_of(panel) == [
        "B has 0.10 in free above it, and its plug can't do with less than 1.00 in."
    ]


def test_two_pinned_rails_that_overlap_name_both():
    # A ends at 6.5, and B starts at 4.5.
    with BackPanel(width=12, height=20) as panel:
        with dinrail(at=5):
            device("A", part=Relay(**TWO))
        with dinrail(at=6):
            device("B", part=Relay(**TWO))
    (error,) = errors_of(panel)
    assert error.startswith("A and B are on top of each other.")


def test_the_distance_between_vertical_rails_counts_too():
    # Turned, A is 2 from the left edge and ends at 2 + 3 = 5. B starts at 8 - 1.5 = 6.5.
    with BackPanel(width=30, height=12) as panel, row():
        with dinrail(vertical=True):
            device("A", part=Relay(**TWO))
        with dinrail(vertical=True, at=8):
            device("B", part=Relay(**TWO))
    (warning,) = warnings_of(panel)
    assert "A has 1.50 in free to the right of it" in warning


def test_parts_that_do_not_face_each_other_have_no_such_gap():
    # B is far to the right of A, so nothing is above it.
    with BackPanel(width=30, height=30) as panel:
        with dinrail():
            device("A", part=Relay(**TWO))
        with dinrail(at=7.5):
            spacer(15)
            device("B", part=Relay(**TWO))
    assert not warnings_of(panel)


def test_a_duct_with_no_length_is_an_error():
    with BackPanel(width=20, height=20) as panel:
        with row():
            duct("1x3")
            spacer()
        with dinrail():
            device("A", part=Relay(width=1, height=3, center=1.5))
    (error,) = errors_of(panel)
    assert error.startswith("The duct has no length")


def test_the_advice_for_it_works():
    with BackPanel(width=20, height=20) as panel:
        with row(grow=1):
            duct("1x3")
            spacer()
        with dinrail():
            device("A", part=Relay(width=1, height=3, center=1.5))
    assert not errors_of(panel)


def test_a_pin_above_an_earlier_rail_has_a_real_distance_too():
    # B ends at 8 + 1.5 = 9.5, and A starts at 12 - 1.5 = 10.5, though A comes first in the file.
    with BackPanel(width=20, height=30) as panel:
        with dinrail(at=12):
            device("A", part=Relay(**TWO))
        with column(), dinrail(at=8):
            device("B", part=Relay(**TWO))
    said = [f.text for f in panel.layout().findings if f.level != "info"]
    assert any("has 1.00 in free" in text for text in said)


def test_end_brackets_have_no_gap_of_their_own_between_two_rails():
    # A ends at 4 + 1.5 = 5.5, and B starts at 7.6 - 1.5 = 6.1: 0.6, and both ask for 0.5. C asks for
    # 2 and starts at 7.1, but nothing is above it.
    def part(height, gap):
        gaps = Gaps(above=gap, below=gap)
        return Relay(width=1, height=height, center=height / 2, gaps=gaps)

    with BackPanel(width=20, height=30) as panel:
        with dinrail(at=4):
            device("A", part=part(3, 0.5))
        with dinrail(at=7.6):
            device("B", part=part(3, 0.5))
            spacer(8)
            device("C", part=part(1, 2))
    assert not [f.text for f in panel.layout().findings if f.level != "info"]


def test_the_gap_of_the_other_maker_is_not_the_shops():
    # A ends at 4 + 1.5 = 5.5, and B starts at 8 - 1.5 = 6.5. Only B asks for something: 4 above it.
    quiet = Relay(width=1, height=3, center=1.5, gaps=Gaps(above=0, below=0))
    loud = Relay(width=1, height=3, center=1.5, gaps=Gaps(above=4))
    with BackPanel(width=20, height=30) as panel:
        with dinrail(at=4):
            device("A", part=quiet)
        with dinrail(at=8):
            device("B", part=loud)
    assert warnings_of(panel) == [
        "A has 1.00 in free below it. By the maker's gap, it should have 4.00 in."
    ]


def test_what_a_part_needs_next_to_one_that_is_screwed_down_is_an_error():
    # DRV is 2 from the edge of the panel, so it ends at 2 + 6 = 8. B starts at 9.7 - 1.5 = 8.2.
    drive = Drive(width=4, height=6, holes=((1, 1),), hole=0.2, gaps=Gaps(above=2, below=2))
    needs = Needs(above=1, why="its plug")
    with BackPanel(width=20, height=30) as panel:
        device("DRV", part=drive)
        with dinrail(at=9.7):
            spacer()
            device("B", part=Relay(width=1, height=3, center=1.5, needs=needs))
            spacer()
    assert errors_of(panel) == [
        "B has 0.20 in free above it, and its plug can't do with less than 1.00 in."
    ]


def test_a_device_with_nothing_across_from_it_has_no_gap_to_the_next_rail():
    # A ends at 4.5 + 1.5 = 6. B starts at 9 - 3 = 6, but far to the right of A.
    needs = Needs(below=1, why="its clip")
    with BackPanel(width=24, height=30) as panel:
        with dinrail(at=4.5):
            device("A", part=Relay(**TWO, needs=needs))
        with dinrail(at=9):
            spacer(12)
            device("B", part=Relay(width=1, height=6, center=3))
    assert not [f.text for f in panel.layout().findings if f.level != "info"]


def test_an_empty_row_does_not_hide_the_duct_after_it():
    # A ends where the duct starts, and asks for 2.
    with BackPanel(width=24, height=30) as panel:
        with dinrail():
            device("A", part=Relay(**TWO))
        with row():
            spacer()
        duct("1x3")
    assert warnings_of(panel) == [
        "A has 0.00 in free below it. By the maker's gap, it should have 2.00 in."
    ]


def test_a_duct_after_a_pin_that_is_out_of_order_is_as_far_as_it_is():
    # A ends at 9.9 + 1.5 = 11.4. The duct is pinned at 12, by its start or by its middle.
    with BackPanel(width=20, height=30) as panel:
        duct("1x3", at=12)
        with column(), dinrail(at=9.9):
            device("A", part=Relay(**TWO, needs=Needs(below=1, why="its clip")))
    layout = panel.layout()
    (a,) = (q for q in layout.placed if getattr(q.item, "tag", "") == "A")
    (d,) = (q for q in layout.placed if type(q.item).__name__ == "Duct")
    real = (d.y - a.y - a.height) / 25.4
    assert any(f"A has {real:.2f} in free below it" in text for text in errors_of(panel))
