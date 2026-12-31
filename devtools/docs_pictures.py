"""Draw the pictures of the docs site, in docs/site/images/.

A picture of a panel comes from the code on its page that saves it, and the small ones on the page of
the parts come from the looks. Run this after a change to a page or to the drawing:

    uv run python devtools/docs_pictures.py

`tests/test_docs.py` fails when a picture is out of date.
"""

from __future__ import annotations

import contextlib
import io
import os
import re
import tempfile
from pathlib import Path

from dinrail._looks import LOOKS
from dinrail._scene import Circle, Line, Rect, Scene
from dinrail._svg import as_svg

SITE = Path(__file__).resolve().parent.parent / "docs" / "site"
IMAGES = SITE / "images"

# The size in mm that each look is drawn at on the page, and its poles or ports. These are for the
# picture only, and aren't the sizes of a real part.
SIZES = {
    "breaker": (54, 81, 3),
    "contactor": (45, 80, 1),
    "controller": (48, 48, 1),
    "disconnect": (60, 90, 1),
    "drive": (50, 90, 1),
    "ethernet switch": (30, 90, 5),
    "fuse": (54, 81, 3),
    "hmi": (100, 72, 1),
    "lock": (30, 30, 1),
    "motor protector": (45, 90, 1),
    "overload": (45, 65, 1),
    "pilot light": (30, 30, 1),
    "plc": (55, 85, 1),
    "plc card": (28, 85, 1),
    "power block": (75, 85, 3),
    "power supply": (40, 95, 1),
    "pushbutton": (30, 30, 1),
    "relay": (27, 78, 1),
    "selector": (30, 30, 1),
    "starter": (45, 100, 1),
    "terminal": (6, 45, 1),
    "timer": (24, 78, 1),
    "transformer": (75, 90, 1),
}

EM = 7.0  # for their pens, about as on the sheet of a small panel
ROUND = ("lock", "pilot light", "pushbutton", "selector")

# A picture of a panel after the change that its page tells the reader to make.
# Its file is the one that the code saves under the name at the end.
CHANGED = {
    "pump-20-sizes.svg": ("quickstart.md", "height=26", "height=20", "pump-sizes.svg"),
    "door-too-shallow.svg": ("door.md", "depth=8", "depth=6", "door.svg"),
    "pump-too-small.svg": ("quickstart.md", "height=26", "height=18", "pump.svg"),
}


def blocks(page: Path) -> list[str]:
    """The Python code of a page, in order. Each one is a layout file of its own."""
    return re.findall(r"^```python\n(.*?)^```", page.read_text(encoding="utf-8"), re.M | re.S)


def drawn(code: str) -> dict[str, str]:
    """Run a layout file in an empty folder, and return the drawings that it saves."""
    before = Path.cwd()
    with tempfile.TemporaryDirectory() as folder:
        os.chdir(folder)
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                exec(compile(code, "layout.py", "exec"), {"__name__": "__main__"})
        finally:
            os.chdir(before)
        return {p.name: p.read_text(encoding="utf-8") for p in Path(folder).glob("*.svg")}


def look(name: str) -> str:
    w, h, ways = SIZES[name]
    outline = (
        Circle("outline", w / 2, h / 2, w / 2) if name in ROUND else Rect("outline", 0, 0, w, h)
    )
    shapes = (*LOOKS[name](w, h, ways), outline)
    return as_svg(Scene(-1, -1, w + 2, h + 2, shapes, EM))


def end_bracket() -> str:
    w, h = 9, 45
    cross = (Line("unit", ((0, 0), (w, h))), Line("unit", ((0, h), (w, 0))))
    return as_svg(Scene(-1, -1, w + 2, h + 2, (*cross, Rect("outline", 0, 0, w, h)), EM))


def pictures() -> dict[str, str]:
    """Every picture of the site, by the name of its file."""
    found = {f"look-{name.replace(' ', '-')}.svg": look(name) for name in LOOKS}
    found["look-end-bracket.svg"] = end_bracket()
    for page in sorted(SITE.glob("*.md")):
        for code in blocks(page):
            found |= drawn(code)
    for name, (page, old, new, file) in CHANGED.items():
        code = blocks(SITE / page)[0]
        assert old in code
        found[name] = drawn(code.replace(old, new))[file]
    shown = "".join(page.read_text(encoding="utf-8") for page in SITE.glob("*.md"))
    return {name: svg for name, svg in found.items() if f"images/{name}" in shown}


def main() -> None:
    IMAGES.mkdir(exist_ok=True)
    wanted = pictures()
    for old in IMAGES.glob("*.svg"):
        if old.name not in wanted:
            old.unlink()
    for name, text in wanted.items():
        (IMAGES / name).write_text(text, encoding="utf-8", newline="\n")
    print(f"Drew {len(wanted)} pictures in {IMAGES}.")


if __name__ == "__main__":
    main()
