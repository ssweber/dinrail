"""Write a scene as a PDF of one page, to print: 11 x 17 in, or A3 for a panel in mm.

The drawing is made to fit the page, and is never larger than full size. The texts are in Helvetica,
which every reader has, so the file embeds no font. A character that isn't in Windows-1252, such as
≤ or Ω, comes from Symbol, which every reader has too. One that neither has prints as "?". The file has no date and isn't compressed, so the same scene always gives the same bytes.
"""

from __future__ import annotations

from . import _helvetica
from ._helvetica import runs, width
from ._scene import HALO, MARKS, STYLES, Circle, Line, Rect, Scene, Shape, Style, Text

PAGES = {"in": (1224.0, 792.0), "mm": (1190.55, 841.89)}  # in points, lying down
POINT = 72 / 25.4  # points in a mm
MARGIN = 0.4 * 72
ROUND = 0.5523  # how far the control points of a quarter circle are, as a share of its radius
MIDDLE = 0.35  # from the baseline up to the middle of the letters, as a share of their size


FONT = "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica{} /Encoding /WinAnsiEncoding >>"
HALF = "/ExtGState << /Half << /ca 0.5 /CA 0.5 >> >>"
SYMBOL = "<< /Type /Font /Subtype /Type1 /BaseFont /Symbol >>"  # it has an encoding of its own
FONTS = f"/F1 {FONT.format('')} /F2 {FONT.format('-Bold')} /F3 {SYMBOL}"
RESOURCES = f"<< /Font << {FONTS} >> {HALF} >>"
# What a PDF page starts with. Inside the page of another tool, its last values would apply.
START = "0 J 0 j 10 M [] 0 d 0 Tc 0 Tw 100 Tz 0 Ts 0 Tr"


def as_part(scene: Scene) -> str:
    """The shapes alone, in mm with y down, for a page of another tool. It needs `RESOURCES`."""
    return "\n".join([START, *(_shape(shape, scene.em) for shape in scene.shapes)])


def as_pdf(scene: Scene, units: str) -> bytes:
    wide, high, scale = _fit(scene, *PAGES[units])
    left = (wide - scale * scene.width) / 2 - scale * scene.x
    top = (high + scale * scene.height) / 2 + scale * scene.y
    # y is up in a PDF. This turns it over, and every number after it is in mm, as in the scene.
    start = f"{_n(scale, 6)} 0 0 {_n(-scale, 6)} {_n(left)} {_n(top)} cm"
    content = "\n".join([start, *(_shape(shape, scene.em) for shape in scene.shapes)]).encode(
        "ascii"
    )
    return _file(
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {_n(wide)} {_n(high)}] /Contents 4 0 R "
        f"/Resources << /Font << /F1 5 0 R /F2 6 0 R /F3 7 0 R >> {HALF} >> >>",
        b"<< /Length %d >>\nstream\n%s\nendstream" % (len(content), content),
        FONT.format(""),
        FONT.format("-Bold"),
        SYMBOL,
    )


def missing(scene: Scene) -> list[str]:
    """The characters that the fonts of a PDF lack."""
    texts = (shape.text for shape in scene.shapes if isinstance(shape, Text))
    return sorted(set().union(*map(_helvetica.missing, texts)))


def _fit(scene: Scene, long: float, short: float) -> tuple[float, float, float]:
    """The page, lying or upright, that shows the scene the largest, and the points for each mm."""

    def scale(page: tuple[float, float]) -> float:
        across, down = page[0] - 2 * MARGIN, page[1] - 2 * MARGIN
        return min(across / scene.width, down / scene.height, POINT)

    page = max(((long, short), (short, long)), key=scale)
    return *page, scale(page)


def _file(*objects: str | bytes) -> bytes:
    out, places = b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n", []
    for i, body in enumerate(objects, 1):
        places.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (
            i,
            body.encode("ascii") if isinstance(body, str) else body,
        )
    table, count = len(out), len(objects) + 1
    out += b"xref\n0 %d\n0000000000 65535 f \n" % count
    out += b"".join(b"%010d 00000 n \n" % place for place in places)
    end = b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n"
    return out + end % (count, table)


def _shape(shape: Shape, em: float) -> str:
    style = STYLES[shape.style].at(em)
    match shape:
        case Rect():
            pen = MARKS[shape.mark].at(em) if shape.mark else style
            path = _rect(shape)
            return _painted(path, style, pen)
        case Line(_, points):
            first, *rest = (f"{_n(x)} {_n(y)}" for x, y in points)
            return _painted(" ".join([first, "m", *(f"{p} l" for p in rest)]), style, style)
        case Circle(_, x, y, r):
            return _painted(_rounded(x - r, y - r, 2 * r, 2 * r, r), style, style)
        case Text():
            return _text(shape, style)


def _painted(path: str, style: Style, pen: Style) -> str:
    out = ["q"]
    if style.see_through:
        out.append("/Half gs")
    if style.fill:
        out.append(f"{_color(style.fill)} rg")
    if pen.stroke:
        out.append(f"{_color(pen.stroke)} RG {_n(pen.width)} w")
    if style.dash:
        out.append(f"[{' '.join(_n(d) for d in style.dash)}] 0 d")
    paint = {(True, True): "B", (True, False): "f", (False, True): "S"}
    return " ".join([*out, path, paint.get((bool(style.fill), bool(pen.stroke)), "n"), "Q"])


def _rect(r: Rect) -> str:
    if r.radius:
        radius = min(r.radius, r.width / 2, r.height / 2)
        return _rounded(r.x, r.y, r.width, r.height, radius)
    return f"{_n(r.x)} {_n(r.y)} {_n(r.width)} {_n(r.height)} re"


def _rounded(x: float, y: float, wide: float, high: float, r: float) -> str:
    """A rectangle with round corners, which is a circle if they are half its size."""
    right, low, k = x + wide, y + high, r * (1 - ROUND)
    steps: list[tuple[str, tuple[float, ...]]] = [
        ("m", (x + r, y)),
        ("l", (right - r, y)),
        ("c", (right - k, y, right, y + k, right, y + r)),
        ("l", (right, low - r)),
        ("c", (right, low - k, right - k, low, right - r, low)),
        ("l", (x + r, low)),
        ("c", (x + k, low, x, low - k, x, low - r)),
        ("l", (x, y + r)),
        ("c", (x, y + k, x + k, y, x + r, y)),
        ("h", ()),
    ]
    return " ".join(" ".join([*(_n(v) for v in values), op]) for op, values in steps)


def _text(t: Text, style: Style) -> str:
    back = {"start": 0.0, "middle": 0.5, "end": 1.0}[t.anchor] * width(t.text, style.bold) * t.size
    down = MIDDLE * t.size
    # The page is turned over, so the letters are turned over once more.
    turn, x, y = (
        ("0 -1 -1 0", t.x + down, t.y + back) if t.turned else ("1 0 0 -1", t.x - back, t.y + down)
    )
    plain = 2 if style.bold else 1
    pieces = (
        f"/F{3 if symbol else plain} {_n(t.size)} Tf ({_escaped(letters)}) Tj"
        for symbol, letters in runs(t.text)
    )
    shown = " ".join([f"{turn} {_n(x)} {_n(y)} Tm", *pieces])
    out = ["q BT"]
    if t.halo:
        # As in the SVG: wide enough to hide a line behind the spaces too, and round.
        out.append(f"{_color(STYLES[t.over].fill)} RG {_n(HALO * t.size)} w 1 j 1 Tr {shown} 0 Tr")
    return " ".join([*out, f"{_color(style.fill)} rg", shown, "ET Q"])


def _escaped(letters: bytes) -> str:
    return "".join(
        f"\\{chr(c)}" if chr(c) in "\\()" else chr(c) if 32 <= c < 127 else f"\\{c:03o}"
        for c in letters
    )


def _color(text: str) -> str:
    """The red, green and blue of a color such as #04a or #c00000, from 0 to 1."""
    digits = text.lstrip("#")
    pairs = [d * 2 for d in digits] if len(digits) == 3 else [digits[i : i + 2] for i in (0, 2, 4)]
    return " ".join(_n(int(pair, 16) / 255) for pair in pairs)


def _n(value: float, places: int = 3) -> str:
    text = f"{value:.{places}f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text
