"""The layout against sizes worked out by hand from the makers' numbers, in mm."""

import runpy
from dataclasses import replace
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

import pytest

from dinrail import BackPanel, LayoutError, Spacing, device, dinrail, duct, row, spacer
from dinrail._parts import PARTS, Needs, RailPart

EXAMPLE = Path(__file__).parent.parent / "examples" / "tumbler.py"
STARTER = "SC-E04P-24VAC+SZ-A11T+TK26E"
MARGIN = 25.4
DUCT = 38.1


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
# Row 1. Above: the PSR reaches 63.5 and asks for 80, so 143.5. Below: 60.5 + 40 = 100.5.
#        T1 is 135.1 high and has 50.8 on both sides, which is 236.7 of the 244.0.
# Row 2. Above: the CLICK CPU reaches 44.4 and asks for 76.2 to duct, so 120.6.
#        Below: the overload reaches 80.6 and has the shop's 50.8, so 131.4.
# Down:   3 ducts of 38.1 + 244.0 + 252.0 = 610.3. The panel has 685.8 - 50.8 = 635.0.
#        The 24.7 that is left goes to row 2, 12.35 on each side of its rail.


def test_rails_are_where_the_hand_calculation_puts_them(tumbler):
    first, second, terminals = lines(tumbler)
    assert first == near(MARGIN + DUCT + 143.5)
    assert second == near(MARGIN + DUCT + 244.0 + DUCT + 12.35 + 120.6)
    # From the right: the margin, a duct, and the terminals' 20.8 + 38.1.
    assert terminals == near(685.8 - MARGIN - DUCT - 58.9)


def test_ducts_are_where_the_hand_calculation_puts_them(tumbler):
    across = sorted(p.y for p in ducts(tumbler) if not p.vertical)
    middle = MARGIN + DUCT + 244.0
    assert across == [near(MARGIN), near(middle), near(685.8 - MARGIN - DUCT)]


def test_the_row_of_the_plc_keeps_heat_away_from_it(tumbler):
    card, starter = placed(tumbler, "AI2"), placed(tumbler, "C1")
    # The rail has 635.0 - 3 ducts - 120.4 for the terminals = 400.3, and its devices need 369.7.
    assert starter.x - (card.x + card.width) == near(76.2 + 400.3 - 369.7)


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
    layout = changed("BackPanel(width=27, height=27)", 'BackPanel("NP2424")')
    (error,) = texts(layout, "error")
    # 604.4 + 50.8 across, and 610.3 + 50.8 down.
    assert "needs a back panel of 25.80 x 26.03 in, and this one is 21.00 x 21.00 in" in error
    assert "takes 9.92 in, mostly for C1" in error


def spots(layout):
    return {p.item.tag: (p.x, p.y) for p in layout.placed if hasattr(p.item, "tag")}


def test_a_device_added_in_free_space_moves_nothing(tumbler):
    supply = 'device("PWS1", part="PSR-24-120-3")'
    after = spots(changed(supply, supply + '; device("CB2", part="GMCB-3D-1")'))
    assert after.pop("CB2")
    assert after == spots(tumbler)


# ---- Spacing ----
#
# Tight has 25.4 above and below every part.
# Row 1: T1 needs 135.1 + 50.8 = 185.9, more than the PSR's 124.0 + 50.8.
# Row 2: the CLICK reaches 44.4 above and its battery door needs 38.1, so 82.5.
#        The overload reaches 80.6 below, so 106.0.
# Down:   114.3 + 185.9 + 188.5 + 50.8 = 539.5.
# Across: 114.3 + 369.7 + the terminals' 44.2 + 50.8, + 50.8 = 629.8. The heat gaps stay.


def test_tight_spacing_saves_room_and_lists_what_it_goes_under():
    size = "BackPanel(width=27, height=27"
    layout = changed(size, 'BackPanel(width=10, height=10, spacing="tight"')
    assert "needs a back panel of 24.80 x 21.24 in" in texts(layout, "error")[0]
    layout = changed(size, 'BackPanel(width=27, height=21.5, spacing="tight"')
    (warning,) = texts(layout, "warning")
    # 546.1 - 539.5 = 6.6 is left, and half of it goes above the rail: 38.1 + 3.3 = 41.4.
    assert "PLC1 has 1.63 of 3.00 in above it" in warning
    assert "CB1" not in warning
    assert not texts(layout, "error")


def test_a_rail_can_have_its_own_spacing():
    with BackPanel(width=20, height=20, spacing="tight") as panel:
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
    with BackPanel(width=20, height=20, spacing=Spacing(duct=0.5, terminals=0.25)) as panel:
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
    with BackPanel(width=20, height=20, spacing=Spacing(0, 0, makers=False)) as panel:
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
    with BackPanel(width=20, height=20) as panel:
        duct("1x3")
        with dinrail(at=4):
            device("ZL1", part="ZL-RTB20")
    # 101.6 down to the line, less 50.8 for the margin and the duct, less the 43.3 of the module.
    assert texts(panel.layout(), "error") == [
        "ZL1 has 0.30 in free above it, and its cable and wires can't do with less than 0.75 in."
    ]


def test_space_that_nobody_measured_is_mentioned():
    breaker = PARTS["GMCB-3D-1"]
    assert isinstance(breaker, RailPart)
    with BackPanel(width=20, height=20) as panel:
        with dinrail():
            device("X1", part=replace(breaker, needs=Needs(unmeasured="its lid lifts up")))
    note = "Check X1 by hand: its lid lifts up, and its size isn't known."
    assert note in texts(panel.layout(), "info")


# ---- Rules ----


def test_a_tall_device_with_a_small_gap_can_lose_to_a_short_one_with_a_large_gap():
    with BackPanel(width=20, height=20) as panel:
        duct("1x3")
        with dinrail():
            device("CB1", part="GMCB-3D-1")  # 41.2 + 50.8 = 92.0
            device("PLC1", part="C0-10DD2E-D")  # 44.4 + 76.2 = 120.6
    assert lines(panel.layout()) == [near(MARGIN + 25.4 + 120.6)]


def test_two_rails_without_a_duct_count_the_gap_once():
    with BackPanel(width=20, height=20) as panel:
        for i in range(2):
            with dinrail():
                device(f"CB{i}", part="GMCB-3D-1")
    first, second = lines(panel.layout())
    assert second - first == near(39.8 + 50.8 + 41.2)


def test_grow_shares_the_room_on_both_sides_of_the_rail():
    with BackPanel(width=20, height=20) as panel:
        duct("1x3")
        with dinrail(grow=1):
            device("CB1", part="GMCB-3D-1")
        duct("1x3")
    spare = 508 - 2 * MARGIN - 2 * 25.4 - (41.2 + 39.8 + 2 * 50.8)
    assert lines(panel.layout()) == [near(MARGIN + 25.4 + 41.2 + 50.8 + spare / 2)]


def test_a_spacer_on_a_rail_pushes_the_next_device_to_the_end():
    with BackPanel(width=20, height=20) as panel:
        with dinrail():
            device("CB1", part="GMCB-3D-1")
            spacer()
            device("CB2", part="GMCB-3D-1")
    last = placed(panel.layout(), "CB2")
    assert last.x + last.width == near(508 - MARGIN)


def test_a_rail_fills_unless_it_has_a_length():
    with BackPanel(width=20, height=20) as panel:
        with dinrail():
            device("CB1", part="GMCB-3D-1")
        with dinrail(length=11):
            device("CB2", part="GMCB-3D-1")
    rails = [p.width for p in panel.layout().placed if p.line is not None]
    assert rails == [near(508 - 2 * MARGIN), near(11 * 25.4)]


def test_a_rail_that_is_too_short_is_an_error():
    with BackPanel(width=20, height=20) as panel:
        with dinrail(length=4):
            device("CB1", part="GMCB-3D-1")
            device("CB2", part="GMCB-3D-1")
    assert texts(panel.layout(), "error") == [
        "The rail is 4.00 in long, and its devices need 4.28 in."
    ]


def test_a_vertical_rail_makes_a_quarter_turn_clockwise():
    with BackPanel(width=20, height=20) as panel:
        with row():
            duct("1x3")
            with dinrail(vertical=True):
                device("CB1", part="GMCB-3D-1")
                device("CB2", part="GMCB-3D-1")
    layout = panel.layout()
    first, second = placed(layout, "CB1"), placed(layout, "CB2")
    line = MARGIN + 25.4 + 50.8 + 39.8
    assert lines(layout) == [near(line)]
    assert (first.y, second.y) == (near(MARGIN), near(MARGIN + 54.4))
    assert first.x + first.width - line == near(41.2)  # the top of the breaker faces right


def test_a_pinned_rail_stays_and_the_room_goes_above_it():
    with BackPanel(width=20, height=30) as panel:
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
    with BackPanel(width=20, height=20) as panel:
        duct("1x3")
        with dinrail(at=4):
            device("PWS1", part="PSR-24-120-3")
    layout = panel.layout()
    assert lines(layout) == [near(4 * 25.4)]
    assert texts(layout, "error") == ["PWS1 reaches 0.50 in into what is next to it."]

    with BackPanel(width=20, height=20) as panel:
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


# ---- Bolts ----


def test_a_duct_stops_short_of_the_bolts():
    with BackPanel("NP2424") as panel:
        with row(grow=1):
            duct("1.5x3")
            spacer()
            duct("1.5x3")
    layout = panel.layout()
    for side in ducts(layout):
        # Bolts at 0.88 from the edge, and 0.5 kept free around each.
        assert side.y == near(1.38 * 25.4)
        assert side.height == near((21 - 2 * 1.38) * 25.4)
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
    assert sum(hasattr(p.item, "tag") for p in layout.placed) == 5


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
    assert {"CB1", "PLC1", "TB3", "R5-8"} <= words
