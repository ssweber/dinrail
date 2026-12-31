"""The PDF and the DXF: the same scene as the SVG, at the right size."""

import os
import re
import subprocess
import sys

import ezdxf
import pytest

from dinrail import Door, LayoutError, Subpanel, device, dinrail, duct
from dinrail._draw import scene_of
from dinrail._dxf import LAYER_OF, as_dxf
from dinrail._helvetica import width
from dinrail._pdf import as_pdf
from dinrail._scene import STYLES, Circle, Line, Rect, Scene, Text


def near(value):
    return pytest.approx(value, abs=0.001)


def pump(label="Main", units="in", width: float = 16, height: float = 20):
    with Subpanel(width=width, height=height, units=units) as panel:
        duct("1.5x3")
        with dinrail():
            device("CB1", part="GMCB-3D-1", label=label)
        duct("1.5x3")
    return panel


def scene(*shapes, width=100.0, height=50.0, x=0.0, y=0.0):
    return Scene(x, y, width, height, shapes, em=10.0)


# ---- PDF ----


def content(pdf: bytes) -> str:
    return pdf.split(b"\nstream\n")[1].split(b"\nendstream")[0].decode("ascii")


def test_each_object_of_a_pdf_is_where_its_table_says():
    pdf = as_pdf(scene_of(pump().layout()), "in")
    start = int(pdf.split(b"startxref\n")[1].split(b"\n")[0])
    assert pdf[start:].startswith(b"xref\n0 8\n")
    places = [int(p) for p in re.findall(rb"(\d{10}) 00000 n ", pdf[start:])]
    assert len(places) == 7
    for i, place in enumerate(places, 1):
        assert pdf[place:].startswith(b"%d 0 obj\n" % i)
    (length,) = re.findall(rb"/Length (\d+)", pdf)
    assert int(length) == len(content(pdf))


@pytest.mark.parametrize(
    ("units", "wide", "high", "page"),
    [
        ("in", 1000, 600, "1224 792"),
        ("in", 600, 1000, "792 1224"),
        ("mm", 1000, 600, "1190.55 841.89"),
        ("mm", 600, 1000, "841.89 1190.55"),
    ],
)
def test_the_page_is_the_way_round_that_shows_the_most(units, wide, high, page):
    pdf = as_pdf(scene(width=wide, height=high), units)
    assert f"/MediaBox [0 0 {page}]".encode() in pdf


def corners_on_the_page(made: Scene, units="in"):
    a, b, c, d, e, f = map(float, content(as_pdf(made, units)).split(" cm")[0].split())
    assert b == c == 0 and a == near(-d)
    right, low = made.x + made.width, made.y + made.height
    return a, (a * made.x + e, d * made.y + f), (a * right + e, d * low + f)


def test_a_large_drawing_fills_the_page_inside_the_margin():
    # 1000 mm on 1224 - 2 x 28.8 points.
    scale, (left, top), (right, low) = corners_on_the_page(
        scene(width=1000.0, height=300.0, x=-80.0, y=-20.0)
    )
    assert scale == near(1166.4 / 1000)
    assert (left, right) == (near(28.8), near(1195.2))
    assert top - low == near(300 * scale) and (top + low) / 2 == near(396)


def test_a_small_drawing_is_full_size():
    scale, _, _ = corners_on_the_page(scene(width=100.0, height=50.0))
    assert scale == near(72 / 25.4)


def test_a_text_is_placed_by_its_width():
    # In Helvetica-Bold, C is 722 wide, B is 722 and 1 is 556. That is 2.0 of the size.
    made = content(as_pdf(scene(Text("tag", 50, 20, "CB1", 10)), "in"))
    assert "1 0 0 -1 40 23.5 Tm /F2 10 Tf (CB1) Tj" in made
    made = content(as_pdf(scene(Text("tag", 50, 20, "CB1", 10, "end")), "in"))
    assert "1 0 0 -1 30 23.5 Tm" in made
    made = content(as_pdf(scene(Text("tag", 50, 20, "CB1", 10, turned=True)), "in"))
    assert "0 -1 -1 0 53.5 30 Tm" in made


def test_signs_that_mean_something_in_a_pdf_are_escaped():
    made = content(as_pdf(scene(Text("text", 0, 0, r"a(b)\é", 5)), "in"))
    assert r"(a\(b\)\\\351) Tj" in made


def test_a_character_that_a_pdf_lacks_is_said(tmp_path, capsys):
    pump(label="5 kł").save(tmp_path / "a.pdf")
    assert 'info: A PDF lacks ł, and has "?" there.' in capsys.readouterr().err


def test_a_pdf_takes_other_signs_from_symbol(tmp_path, capsys):
    # 243 (octal) and W are ≤ and Ω in the encoding of Symbol, which is F3.
    text = Text("text", 0, 0, "R ≤ 5 kΩ", 10)
    made = content(as_pdf(scene(text), "in"))
    f1, f3 = "/F1 10 Tf", "/F3 10 Tf"
    assert rf"{f1} (R ) Tj {f3} (\243) Tj {f1} ( 5 k) Tj {f3} (W) Tj" in made
    pump(label="R ≤ 5 kΩ").save(tmp_path / "a.pdf")
    assert "lacks" not in capsys.readouterr().err


def test_the_width_of_a_text_counts_both_fonts():
    # From the metrics: R is 722, a space 278 and ≤ 549.
    assert width("R ≤", bold=False) == near(1.549)
    # The ohm sign counts as a capital omega: 768.
    assert width("\u2126", bold=True) == width("\u03a9", bold=True) == near(0.768)


# ---- DXF ----


def read(tmp_path, block, name="a.dxf"):
    block.save(tmp_path / name)
    doc = ezdxf.readfile(tmp_path / name)
    audit = doc.audit()
    assert not audit.errors and not audit.fixes
    return doc


def on(doc, layer, kind="*"):
    return list(doc.modelspace().query(f'{kind}[layer=="{layer}"]'))


@pytest.mark.parametrize(("units", "code", "size"), [("in", 1, (16, 20)), ("mm", 4, (400, 500))])
def test_a_dxf_is_full_size_in_the_unit_of_the_panel(tmp_path, units, code, size):
    doc = read(tmp_path, pump(units=units, width=size[0], height=size[1]))
    assert doc.units == code
    (panel,) = on(doc, "PANEL")
    wide, high = size
    corners = [tuple(p) for p in panel.get_points("xy")]
    assert panel.closed and corners == [(0, 0), (wide, 0), (wide, -high), (0, -high)]


def test_a_dxf_opens_with_the_whole_drawing_in_view(tmp_path):
    # The sheet is 300 x 120 mm, with its top left corner at 20 left of 0,0 and 10 above it.
    path = tmp_path / "a.dxf"
    wide = Scene(-20, -10, 300, 120, (Line("dim", ((0.0, 0.0), (250.0, 0.0))),), 10)
    path.write_bytes(as_dxf(wide, "mm"))
    doc = ezdxf.readfile(path)
    assert tuple(doc.header["$EXTMIN"])[:2] == tuple(doc.header["$LIMMIN"])[:2] == (-20, -110)
    assert tuple(doc.header["$EXTMAX"])[:2] == tuple(doc.header["$LIMMAX"])[:2] == (280, 10)
    (view,) = doc.viewports.get_config("*Active")
    assert tuple(view.dxf.center)[:2] == (130, -50)
    assert view.dxf.height == 200  # 300 wide fits in a window of 3 to 2


def test_the_numbers_of_a_dxf_show_on_black(tmp_path):
    doc = read(tmp_path, pump())
    for layer in ("DIMENSIONS", "HOLES", "CUTOUTS"):
        assert doc.layers.get(layer).dxf.color not in (0, 5), layer


def test_the_cutouts_have_a_layer_with_nothing_else(tmp_path):
    with Door(width=20, height=24) as door:
        device("TC1", part="SL4848-RR-D", at=(5, 16))
        device("PB1", part="GCX1100", at=(8, 16))
    doc = read(tmp_path, door)
    square, circle = on(doc, "CUTOUTS")
    half = 22.5 / 25.4  # the cutout is 45 x 45 mm
    xs, ys = zip(*square.get_points("xy"), strict=True)
    assert (min(xs), max(xs)) == (near(5 - half), near(5 + half))
    assert (min(ys), max(ys)) == (near(-16 - half), near(-16 + half))
    assert tuple(circle.dxf.center)[:2] == (8, -16)
    assert circle.dxf.radius == near(11.25 / 25.4)


def test_every_style_has_a_layer():
    assert set(LAYER_OF) == set(STYLES) - {"paper"}


def test_a_line_has_a_gap_where_a_number_is(tmp_path):
    # "11" is 1.112 of its size of 10, with 0.3 more on both sides: 41.44 to 58.56.
    across = Line("dim", ((0.0, 20.0), (100.0, 20.0)))
    beside = Line("dim", ((0.0, 30.0), (100.0, 30.0)))
    number = Text("size", 50, 20, "11", 10, halo=True)
    path = tmp_path / "a.dxf"
    path.write_bytes(as_dxf(scene(across, beside, number), "mm"))
    lines = on(ezdxf.readfile(path), "DIMENSIONS", "LWPOLYLINE")
    ends = [[p[0] for p in line.get_points("xy")] for line in lines]
    assert ends == [[0, near(41.44)], [near(58.56), 100], [0, 100]]


def test_a_turned_number_breaks_an_upright_line(tmp_path):
    number = Text("size", 20, 50, "11", 10, "start", turned=True, halo=True)
    path = tmp_path / "a.dxf"
    path.write_bytes(as_dxf(scene(Line("dim", ((20.0, 0.0), (20.0, 100.0))), number), "mm"))
    lines = on(ezdxf.readfile(path), "DIMENSIONS", "LWPOLYLINE")
    # It reads up from 50: it is from 50 to 38.88, with 3 more on both sides.
    ends = [[-p[1] for p in line.get_points("xy")] for line in lines]
    assert ends == [[0, near(35.88)], [53, 100]]


def test_an_error_is_red_in_a_dxf(tmp_path):
    with Door(width=20, height=10) as door:
        device("PB1", part="GCX1100", at=(5, 5))
        device("PB2", part="GCX1100", at=(5.5, 5))
    doc = read(tmp_path, door)
    assert any(e.dxf.color == 1 for e in on(doc, "DEVICES"))
    (banner,) = [t for t in on(doc, "SHEET", "TEXT") if "DO NOT CUT" in t.dxf.text]
    assert banner.dxf.color == 1


def test_letters_of_any_kind_are_kept_in_a_dxf(tmp_path):
    doc = read(tmp_path, pump(label="é 5 kΩ"))
    assert "é 5 kΩ" in [t.dxf.text for t in on(doc, "TAGS", "TEXT")]


def test_a_dxf_without_its_package_says_what_to_install(tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, "ezdxf", None)
    with pytest.raises(LayoutError, match=r'pip install "dinrail\[dxf\]"'):
        pump().save(tmp_path / "a.dxf")


# ---- All of them ----


@pytest.mark.parametrize("kind", ["svg", "pdf", "dxf"])
def test_the_same_layout_gives_the_same_file(tmp_path, kind):
    first, second = tmp_path / f"a.{kind}", tmp_path / f"b.{kind}"
    pump().save(first)
    pump().save(second)
    assert first.read_bytes() == second.read_bytes()
    assert first.stat().st_size > 1000


def test_the_sizes_are_written_in_each_format_too(tmp_path):
    pump().save_sizes(tmp_path / "sizes.pdf")
    assert (tmp_path / "sizes.pdf").read_bytes().startswith(b"%PDF")


def test_a_format_that_dinrail_does_not_write(tmp_path):
    with pytest.raises(LayoutError, match=r"\.svg, \.pdf and \.dxf, not \.png"):
        pump().save(tmp_path / "a.png")


def test_every_shape_is_in_the_pdf():
    shapes = (
        Rect("device", 1, 1, 5, 5, mark="error"),
        Rect("look", 1, 1, 5, 5, radius=1),
        Rect("outside", 1, 1, 5, 5),
        Circle("cutout", 5, 5, 2),
        Line("dim", ((0, 0), (1, 1), (2, 0))),
    )
    made = content(as_pdf(scene(*shapes), "in")).splitlines()[1:]
    assert len(made) == len(shapes)
    assert "0.753 0 0 RG 1.35 w" in made[0] and made[0].endswith("B Q")
    assert "/Half gs" in made[2] and made[2].endswith("f Q")
    assert "[3 2] 0 d" in made[3] and made[3].endswith("S Q")
    assert "0 0 m 1 1 l 2 0 l S" in made[4]


def test_a_dxf_is_the_same_in_another_run():
    code = (
        "import hashlib; from dinrail import *; from dinrail._draw import scene_of;"
        "from dinrail._dxf import as_dxf\n"
        "with Subpanel(width=9, height=9) as p, dinrail(): device('A', part='GMCB-3D-1')\n"
        "print(hashlib.sha256(as_dxf(scene_of(p.layout()), 'in')).hexdigest())"
    )
    runs = [
        subprocess.run(
            [sys.executable, "-c", code],
            env={**os.environ, "PYTHONHASHSEED": seed},
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        for seed in ("1", "2", "3")
    ]
    assert len(set(runs)) == 1
