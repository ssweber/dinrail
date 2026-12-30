import pytest

from dinrail.hardware import PARTS
from dinrail.hardware.generic import OnRail

RAIL_PARTS = [p for p in PARTS.values() if isinstance(p, OnRail)]

# The full height that each maker's drawing prints.
PRINTED_HEIGHT = {
    "GMCB-3D-1": 81.0,
    "PSR-24-120-3": 124.0,
    "C0-10DD2E-D": 85.0,
    "C0-04THM": 85.0,
    "C2-03CPU": 85.0,
    "KN-T12GRY": 44.2,
    "KPR-SCE-24VACDC-1": 90.5,
    "RS4N-DE": 69.0,
    "ZL-RTB20": 86.8,
    "SC-E04P-24VAC": 80.0,
    "DN-EB35": 58.0,
    "DN-TL14-A": 78.6,
    "DN-Q12B-2-2-A": 87.5,
    "DN-QG12-2-2": 87.5,
    "DN-G10": 58.0,
    "DN-F10MN": 67.8,
    "787-1668-106-000": 127.0,
    "PSB24-120S": 121.0,
    "011419-00": 61.0,
    "FAZ-C20/3-NA": 105.0,
    "FAZ-C5/2-NA": 105.0,
    "SE2-SW5U": 114.5,
    "MOSAIC-M1": 113.6,
    "MOSAIC-MOR4S8": 113.6,
    "P1-RX": 77.0,
}


@pytest.mark.parametrize("name", PRINTED_HEIGHT)
def test_the_height_is_the_printed_one(name):
    part = PARTS[name]
    assert part.height == pytest.approx(PRINTED_HEIGHT[name], abs=0.05)


@pytest.mark.parametrize("part", PARTS.values(), ids=lambda p: p.part)
def test_every_part_cites_the_maker(part):
    assert part.source.startswith("https://")


@pytest.mark.parametrize("part", PARTS.values(), ids=lambda p: p.part)
def test_every_published_gap_cites_the_maker(part):
    gaps = part.gaps
    values = (gaps.above, gaps.below, gaps.beside, gaps.beside_heat, gaps.duct, gaps.door)
    assert any(v is not None for v in values) == bool(gaps.source)


@pytest.mark.parametrize("name", ["C0-10DD2E-D", "C2-03CPU"])
def test_click_modules_share_a_rail(name):
    cpu, card = PARTS[name], PARTS["C0-04THM"]
    assert isinstance(cpu, OnRail) and isinstance(card, OnRail)
    assert cpu.above == pytest.approx(card.above, abs=0.2)


@pytest.mark.parametrize("part", RAIL_PARTS, ids=lambda p: p.part)
def test_every_need_says_why_and_cites_the_maker(part):
    needs = part.needs
    if any(v is not None for v in (needs.above, needs.below, needs.left, needs.right)):
        assert needs.why and needs.source.startswith("https://")
