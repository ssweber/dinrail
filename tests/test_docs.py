"""The docs site: its code runs, its pictures are up to date, and its lists are complete."""

import re
import sys
from pathlib import Path

import pytest

from dinrail.hardware import PARTS, generic

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "devtools"))

from docs_pictures import IMAGES, SITE, pictures  # noqa: E402

PAGES = sorted(SITE.glob("*.md"))


def test_the_pictures_are_up_to_date():
    kept = {p.name: p.read_text(encoding="utf-8") for p in IMAGES.iterdir()}
    wanted = pictures()
    assert kept.keys() == wanted.keys()
    old = [name for name in wanted if kept[name] != wanted[name]]
    assert not old, "Run `uv run python devtools/docs_pictures.py`."


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.name)
def test_links_lead_to_a_file(page):
    text = page.read_text(encoding="utf-8")
    for link in re.findall(r"\]\((?!https?:|#)([^)#]+)", text):
        assert (SITE / link).is_file(), link


def test_the_nav_lists_every_page():
    nav = (ROOT / "mkdocs.yml").read_text(encoding="utf-8")
    assert {p.name for p in PAGES} == set(re.findall(r": (\w+\.md)$", nav, re.M))


def test_the_page_of_the_parts_is_complete():
    text = (SITE / "parts.md").read_text(encoding="utf-8")
    listed = dict(re.findall(r"^\| `([^`]+)` \| (.+) \|$", text, re.M))
    assert {k: listed.get(k) for k in PARTS} == {k: p.what for k, p in PARTS.items()}
    assert not [name for name in generic.__all__ if f"`{name}`" not in text]


def test_the_quickstart_quotes_the_real_finding():
    text = " ".join((SITE / "quickstart.md").read_text(encoding="utf-8").split())
    drawing = pictures()["pump-too-small.svg"]
    assert (
        "It needs a back panel of at least 16.00 x 19.38 in, and this one is 16.00 x 18.00 in."
        in text
    )
    assert "It needs at least 16 x 19 3/8 in, and has 16 x 18." in drawing
