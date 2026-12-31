"""What another tool gets to place on a page of its own. It relies on these names and rules."""

import re
from collections import Counter
from collections.abc import Sequence
from typing import Any, Protocol
from xml.etree import ElementTree

import pytest

from dinrail import Door, Subpanel, bracket, column, device, dinrail, duct, row, spacer
from dinrail._pdf import as_pdf
from dinrail.hardware.generic import Lock, Relay


def panel(part="PSR-24-120-3", title=""):
    with Subpanel(width=16, height=20, title=title) as made:
        duct("1x3")
        with dinrail():
            device("PS1", part=part, label="24 VDC")
        duct("1x3")
    return made


def door():
    with Door(width=20, height=10) as made:
        device("PB1", part="GCX1100", at=(5, 5))
    return made


def elements(picture):
    return list(ElementTree.fromstring(f"<svg>{picture.svg}</svg>"))


def said(picture):
    return [e.text for e in elements(picture) if e.tag == "text"]


@pytest.mark.parametrize("make", [panel, door])
def test_the_drawing_starts_at_0_0_and_has_no_tables(make):
    picture = make().picture()
    paper = elements(picture)[0].attrib
    assert (paper["x"], paper["y"]) == ("0", "0")
    assert float(paper["width"]) == pytest.approx(picture.width, abs=0.001)
    assert float(paper["height"]) == pytest.approx(picture.height, abs=0.001)
    assert "Parts" not in said(picture)


def test_the_size_is_in_mm():
    # The panel is 16 in wide and 20 in high, and its outline is the only one in this style.
    boxes = [
        # Its pen is 0.135 of 508 / 62 mm.
        e.attrib
        for e in elements(panel().picture())
        if "stroke-width: 1.106;" in e.get("style")
    ]
    assert [(b["width"], b["height"]) for b in boxes] == [("406.4", "508")]


@pytest.mark.parametrize("make", [panel, door])
def test_each_element_states_its_own_look(make):
    for element in elements(make().picture()):
        assert not {"class", "id"} & set(element.attrib)
        look = dict(rule.split(": ") for rule in element.attrib["style"].split("; "))
        assert {"fill", "stroke", "stroke-linecap", "stroke-linejoin", "opacity"} <= set(look)
        if element.tag == "text":
            assert {"font-family", "font-size", "text-anchor", "dominant-baseline"} <= set(look)


def test_the_pdf_part_needs_only_its_own_resources():
    picture = panel().picture()
    assert picture.pdf.isascii()
    used = set(re.findall(r"/(\w+) (?:[\d.]+ Tf|gs)", picture.pdf))
    assert used <= set(re.findall(r"/(F1|F2|F3|Half) <<", picture.pdf_resources))
    assert not re.search(r"\d+ \d+ R\b", picture.pdf_resources)
    assert picture.pdf_resources.count("<<") == picture.pdf_resources.count(">>")


def test_an_error_is_in_the_drawing_and_in_the_findings():
    picture = panel(part="NOPE").picture()
    assert "DO NOT BUILD. 1 error." in said(picture)
    (error,) = [f for f in picture.findings if f.level == "error"]
    assert "NOPE" in error.text
    assert re.search(r"test_picture\.py:\d+$", error.where)


def test_a_character_that_the_pdf_lacks_is_a_finding():
    made = Subpanel(width=16, height=20)
    with made, dinrail():
        device("R1", part="PSR-24-120-3", label="5 kł")
    assert [f.text for f in made.picture().findings if "PDF" in f.text] == [
        'A PDF lacks ł, and has "?" there.'
    ]


def test_it_is_the_same_each_time_and_prints_nothing(capsys):
    made = panel(part="NOPE")
    first, again, other = made.picture(), made.picture(), panel(part="NOPE").picture()
    assert first.svg == again.svg == other.svg
    assert first.pdf == again.pdf == other.pdf
    assert [f.text for f in first.findings] == [f.text for f in other.findings]
    assert capsys.readouterr() == ("", "")


def test_the_whole_pdf_has_the_same_fonts():
    from dinrail._draw import scene_of

    whole = as_pdf(scene_of(panel().layout()), "in").decode("latin-1")
    assert set(re.findall(r"/BaseFont /[\w-]+", whole)) == set(
        re.findall(r"/BaseFont /[\w-]+", panel().picture().pdf_resources)
    )


def test_what_the_tables_would_have_said_is_handed_over():
    # The label has no room at six narrow parts, so the sheet has it in its notes.
    narrow = Relay("N", width=0.25, height=2, center=1)
    with Subpanel(width=16, height=20, notes="Ground the door.") as made, dinrail():
        for i in range(6):
            device(f"R{i}", part=narrow, label=f"Conveyor {i} run")
    picture = made.picture()
    assert picture.notes[0] == "Ground the door."
    assert "R4: Conveyor 4 run" in picture.notes
    (left,) = [f.text for f in picture.findings if "Only the tables" in f.text]
    assert "Ground the door; " in left
    assert "R4: Conveyor 4 run" in left


@pytest.mark.parametrize("make", [panel, door])
def test_the_tables_are_a_drawing_of_their_own(make):
    made = make()
    drawing, table = made.picture(), made.table.picture()
    assert "Parts" in said(table)
    assert "0,0" not in said(table)
    # The texts have the sizes that they have beside the panel, so one scale fits both.
    sizes = [set(re.findall(r"font-size: ([\d.]+)px", p.svg)) for p in (drawing, table)]
    assert sizes[1] <= sizes[0]
    # ferrule knows an object by its identity, and reports the same finding only once.
    assert made.table is made.table
    assert table.findings == made.layout().findings


def test_the_tables_say_what_the_drawing_leaves_out():
    with Subpanel(width=16, height=20, notes="Ground the door.") as made, dinrail():
        device("X1", part="NOPE")
        device("PS1", part="PSR-24-120-3")
    texts = said(made.table.picture())
    assert {"Errors", "Parts", "Cut list", "Notes", "Ground the door."} <= set(texts)
    assert made.table.picture().notes == ()


def test_a_drawing_that_leaves_nothing_out_says_nothing():
    picture = panel().picture()
    assert picture.notes == ()
    assert not [f for f in picture.findings if "Only the tables" in f.text]


def listed(block):
    return [(d.tag, d.part_number, d.count) for d in block.devices]


def test_a_panel_lists_its_devices_in_the_order_of_the_file():
    with Subpanel(width=30, height=30) as made:
        with dinrail():
            device("CB1", part="GMCB-3D-1")
            bracket()
            device("", part="KN-EB3")
            device("", part="GMCB-3D-1")
            device("TB1", part="KN-T12GRY", count=6)
        with row():
            with column(), dinrail():
                device("CR1", part=Relay(width=1, height=3))
            device("DRV1", part="no such part")
            with dinrail(vertical=True, length=10):
                device("CR2", part="KPR-SCE-24VACDC-1")
        with dinrail():
            device("EB1", part="KN-EB3")
    assert listed(made) == [
        ("CB1", "GMCB-3D-1", 1),
        ("", "GMCB-3D-1", 1),  # the tag is missing, and the other tool can say so
        ("TB1", "KN-T12GRY", 6),
        ("CR1", "", 1),
        ("DRV1", "no such part", 1),
        ("CR2", "KPR-SCE-24VACDC-1", 1),
        ("EB1", "KN-EB3", 1),  # an end bracket with a tag
    ]


def test_a_door_lists_its_devices_with_the_same_names():
    assert listed(door()) == [("PB1", "GCX1100", 1)]


def test_a_lock_that_comes_with_the_enclosure_says_so():
    with Door(width=20, height=10) as made:
        device("PB1", part="GCX1100", at=(5, 5))
        device("LOCK1", part=Lock(width=1, height=1), at=(15, 5))
    assert [d.part.with_door for d in made.devices] == [False, True]


@pytest.mark.parametrize("make", [panel, door])
def test_a_device_says_where_it_is_in_the_file(make):
    [found] = make().devices
    line = found.site.line
    assert found.site.file.endswith("test_picture.py")
    with open(found.site.file, encoding="utf-8") as file:
        assert f'device("{found.tag}"' in file.readlines()[line - 1]


# ---- Without the warnings ----


def crowded(part="PSR-24-120-3"):
    """A panel with a warning, for a rail that is pinned too near to a duct."""
    with Subpanel(width=16, height=20) as made:
        duct("1x3")
        with dinrail(at=5):
            device("PS1", part=part)
    return made


def shallow(depth: float = 8):
    """A door with a warning, because it is smaller than the panel behind it. With less depth, it has
    an error too.
    """
    with Subpanel(width=20, height=12) as behind, dinrail(at=5):
        device("PLC1", part="C0-10DD2E-D")
    with Door(width=20, height=10, panel=behind, depth=depth) as made:
        device("PB1", part="GCX1100", at=(4, 5))
    return made


def orange(picture):
    return "#b45000" in picture.svg


def too_near():
    """A panel with an error for a gap: the battery door of the PLC has no room to open."""
    with Subpanel(width=16, height=20) as made:
        duct("1x3")
        with dinrail(at=4.5):
            device("PLC1", part="C0-10DD2E-D")
            spacer()
    return made


def too_small():
    """A panel that doesn't fit, with a warning too."""
    with Subpanel(width=16, height=8) as made:
        duct("1x3")
        with dinrail(at=5):
            device("PS1", part="PSR-24-120-3")
        duct("1x3")
        with dinrail():
            device("PS2", part="PSR-24-120-3")
        duct("1x3")
    return made


def shrunk():
    """A panel with smaller gaps to fit."""
    with Subpanel(width=16, height=8.5) as made:
        duct("1x3")
        with dinrail():
            device("PS1", part="PSR-24-120-3", label="24 VDC")
        duct("1x3")
    return made


def of_a_warning(made, table):
    """The texts that only the warnings and the small gaps bring."""
    if not table:
        return {t for t in said(made.picture()) if t and t.startswith("DESIGNER CHECK")}
    small = [f for f in made.layout().findings if f.level == "warning" or f.small]
    return {"Warnings", *(f.text for f in small)}


@pytest.mark.parametrize("make", [panel, crowded, shrunk, too_near, too_small, door, shallow])
def test_nothing_but_the_warnings_goes_away(make):
    made = make()
    for table, shown in enumerate((made, made.table)):
        loud, quiet = shown().picture(), shown(warnings=False).picture()
        texts, left = Counter(said(loud)), Counter(said(quiet))
        gone = [t for t in (texts - left).elements() if t not in of_a_warning(made, table)]
        if not table:  # the two numbers at a small gap
            marks = [e.text for e in elements(loud) if "#b45000" in e.get("style", "")]
            gone = [t for t in gone if t not in marks]
        elif "Less space than recommended" in texts:  # the first table, up to the next one
            rows = said(loud)
            start = rows.index("Less space than recommended")
            cells = Counter(rows[start : rows.index("Parts")])
            gone = list((Counter(gone) - cells).elements())
        else:  # a long warning is on several lines
            words = " ".join(of_a_warning(made, table))
            gone = [t for t in gone if t != "-" and t.removeprefix("- ") not in words]
        assert not gone
        assert not orange(quiet)
        assert not [f for f in quiet.findings if f.level == "warning" or f.small]
        kept = [f.text for f in loud.findings if f.level != "warning" and not f.small]
        assert [f.text for f in quiet.findings] == kept


@pytest.mark.parametrize("table", [False, True])
def test_a_panel_without_its_warnings_has_no_trace_of_them(table):
    made = crowded()
    shown = made.table if table else made
    loud, quiet = shown().picture(), shown(warnings=False).picture()
    assert orange(loud) or "Less space than recommended" in said(loud)
    assert [f for f in loud.findings if f.level == "warning"]
    text = " ".join(filter(None, said(quiet)))
    assert not re.search("DESIGNER CHECK|Less space|Warnings", text)
    assert [f for f in made.layout().findings if f.level == "warning"]


def test_a_gap_that_is_small_by_choice_is_left_out_with_the_warnings():
    with Subpanel(width=16, height=20, spacing="tight") as made:
        duct("1x3")
        with dinrail():
            device("PS1", part="PSR-24-120-3")
        duct("1x3")
        spacer()
    assert "Less space than recommended" in said(made.table.picture())
    assert "Less space than recommended" not in said(made.table(warnings=False).picture())


@pytest.mark.parametrize(
    ("make", "banner"),
    [
        (lambda: crowded("NOPE"), "DO NOT BUILD. 1 error."),
        (too_near, "DO NOT BUILD. 1 error."),
        (too_small, "DOES NOT FIT. DO NOT BUILD."),
        (lambda: shallow(1), "DO NOT CUT."),
    ],
)
def test_an_error_is_never_left_out(make, banner):
    made = make()
    errors = [f for f in made.layout().findings if f.level == "error"]
    assert errors
    for shown in (made, made.table):
        assert [f for f in shown(warnings=False).picture().findings if f.level == "error"] == errors
    quiet = made(warnings=False).picture()
    assert [t for t in said(quiet) if t and t.startswith(banner)]
    assert "Errors" in said(made.table(warnings=False).picture())


def test_a_gap_with_an_error_is_red():
    for picture in (too_near().picture(), too_near()(warnings=False).picture()):
        (has,) = [e for e in elements(picture) if e.text == "0.75"]
        assert "#c00000" in has.attrib["style"] and not orange(picture)


def test_a_door_leaves_out_its_note_on_small_room_too():
    with Subpanel(width=20, height=10) as behind, dinrail(at=5):
        device("PLC1", part="C0-10DD2E-D")
    with Door(width=20, height=10, panel=behind, depth=6) as made:
        device("PB1", part="GCX1100", at=(4, 5))
    assert [f for f in made.picture().findings if "Some room is less" in f.text]
    assert not [f for f in made(warnings=False).picture().findings if "Some room" in f.text]


def test_a_note_that_is_not_about_small_gaps_stays():
    made = crowded("FAZ-C5/2-NA")  # its maker states no gap
    for shown in (made, made.table):
        notes = [f.text for f in shown(warnings=False).picture().findings if f.level == "info"]
        assert any("no maker's gap" in text for text in notes)


def test_a_label_is_on_the_panel_or_in_the_table_whichever_has_its_warnings():
    # Only the numbers at the small gap leave no room for the label.
    with Subpanel(width=16, height=20) as made:
        duct("1x3")
        with dinrail(at=4):
            device("D1", part="KN-T12GRY", label="24 VDC supply")
    assert "24 VDC supply" not in said(made.picture())
    for one in (True, False):
        for other in (True, False):
            shown = made(warnings=one).picture(), made.table(warnings=other).picture()
            assert "24 VDC supply" in " ".join(t for p in shown for t in said(p) if t)


def test_a_door_without_its_warnings_has_no_banner():
    made = shallow()
    assert "DESIGNER CHECK: 1 warning." in said(made.picture())
    quiet = made(warnings=False).picture()
    assert not orange(quiet) and "PB1" in said(quiet)
    assert "Warnings" in said(made.table.picture())
    assert "Warnings" not in said(made.table(warnings=False).picture())


class HasPicture(Protocol):
    """What ferrule asks of an object in `show=`."""

    def picture(self) -> Any: ...


def sheet(show: Sequence[HasPicture]) -> list[Any]:
    return [item.picture() for item in show]


@pytest.mark.parametrize("made", [crowded(), shallow()])
def test_ferrule_takes_each_of_them(made: Subpanel | Door):
    # `make lint` checks the types of these lines too.
    assert all(sheet([made, made.table]))
    assert all(sheet([made(warnings=False), made.table(warnings=False)]))
    assert all(sheet([made(warnings=False).table]))


@pytest.mark.parametrize("make", [crowded, shallow])
def test_another_tool_gets_the_same_object_each_time(make):
    made = make()
    for shown in (made, made.table):
        assert shown() is shown(warnings=True) is shown
        assert shown(warnings=False) is shown(warnings=False)
    assert made(warnings=False).table is made.table(warnings=False)


@pytest.mark.parametrize("make", [crowded, shallow])
@pytest.mark.parametrize("tables", [False, True])
def test_a_file_without_the_warnings(make, tables, tmp_path, capsys):
    made, path = make(), tmp_path / "a.svg"
    made.save(path, tables=tables)
    assert "warning:" in capsys.readouterr().err
    assert "DESIGNER CHECK" in path.read_text(encoding="utf-8")
    layout = made.save(path, tables=tables, warnings=False)
    assert "warning:" not in capsys.readouterr().err
    assert "DESIGNER CHECK" not in path.read_text(encoding="utf-8")
    assert [f for f in layout.findings if f.level == "warning"]  # for a script that asks
