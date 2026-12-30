"""Sizes of the parts that the examples use, in mm.

Every size hangs from the line where the part clips onto its rail: `above` and `below` reach from
the rail's centerline to the edges, and `depth` reaches from the rail's front face to the front of
the part. See docs/prd.md.

Never type a size from memory. Read it from the maker's drawing and cite it in `source`. `rail`
says how the rail's position is known:

- "printed": the drawing dimensions it.
- "worked out": it follows from printed dimensions.
- "scaled": measured on the drawing's own lines, after checking the scale against a printed
  dimension. Good to about 0.5 mm.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Literal

INCH = 25.4
_ADC = "https://cdn.automationdirect.com/static/"
_2D = _ADC + "drawings/2d/{}.pdf"


@dataclass(frozen=True)
class Gaps:
    """The free space that a maker recommends around a part. None: the maker says nothing."""

    above: float | None = None
    below: float | None = None
    beside: float | None = None
    beside_heat: float | None = None  # beside a part that gives off heat
    duct: float | None = None
    door: float | None = None  # to the enclosure, the door, or a device in the door
    source: str = ""


@dataclass(frozen=True)
class Needs:
    """The free space without which a part can't be used, on each side of it. None: nothing known.

    This isn't advice, as `Gaps` is. With less, a plug doesn't fit or a door doesn't open. The sides
    are those of the part, so they turn with it on a vertical rail.
    """

    above: float | None = None
    below: float | None = None
    left: float | None = None
    right: float | None = None
    why: str = ""  # what needs the space, such as "its cable plug"
    source: str = ""
    unmeasured: str = ""  # something that needs space, but nobody has the number yet


@dataclass(frozen=True)
class Cover:
    """The plate that closes the open side of a group of terminals. A group has one."""

    part: str
    width: float
    source: str
    what: str = "End cover"


@dataclass(frozen=True)
class RailPart:
    """A part that clips onto a 35 mm rail."""

    part: str
    width: float
    above: float
    below: float
    depth: float
    rail: Literal["printed", "worked out", "scaled"]
    source: str
    gaps: Gaps = field(default_factory=Gaps)
    needs: Needs = field(default_factory=Needs)
    what: str = ""  # what it is, in a few words, for the parts list
    terminal: bool = False  # a terminal block, which has a spacing of its own
    cover: Cover | None = None  # what closes the open side of a group of them
    ends: str = ""  # the end bracket that holds a group of them on the rail
    bracket: bool = False  # an end bracket. No wire goes to it, so it asks for no space.
    heat: bool = False
    clip: float = 0.0  # how far a release clip or a plug reaches past `below`
    note: str = ""

    @property
    def height(self) -> float:
        return self.above + self.below


@dataclass(frozen=True)
class PanelPart:
    """A part that is screwed to the panel. Its depth starts at the panel."""

    part: str
    width: float
    height: float
    depth: float
    # Between the centers of the slots: across, down. They are centered on the body.
    holes: tuple[float, float]
    slot: tuple[float, float]
    source: str
    what: str = ""
    heat: bool = False
    note: str = ""


_CLICK_GAPS = Gaps(
    beside_heat=3 * INCH,
    duct=3 * INCH,
    door=2 * INCH,
    source=_ADC + "manuals/c0userm/ch3.pdf, pages 3-15 and 3-16",
)
_PSR_GAPS = Gaps(
    above=80,
    below=40,
    beside=5,
    beside_heat=25,
    source=_ADC + "manuals/psxinstall/psr241203.pdf, page 1, mounted upright",
)
_FUJI = _ADC + "specs/fujimc9150.pdf"

_RAIL_PARTS = (
    RailPart(
        "GMCB-3D-1",
        width=54.4,
        above=41.2,
        below=39.8,
        depth=73.7,  # 79.2 overall, less the 5.5 that reaches behind the rail's face
        rail="scaled",
        what="Circuit breaker, 3-pole",
        source=_2D.format("GMCB-3D-1"),
        clip=6.3,
    ),
    RailPart(
        "PSR-24-120-3",
        width=38.0,
        above=63.5,
        below=60.5,
        depth=125.0,
        rail="printed",
        what="Power supply, 24 VDC",
        source=_2D.format("PSR-24-120-3"),
        gaps=_PSR_GAPS,
        heat=True,
        clip=5.0,
    ),
    RailPart(
        "C0-10DD2E-D",
        width=53.5,
        above=44.4,
        below=40.6,
        depth=80.8,  # 75.0 + 9.4 overall. The part behind the rail's face is scaled.
        rail="scaled",
        what="CLICK PLC",
        source=_2D.format("C0-10DD2E-D"),
        gaps=_CLICK_GAPS,
        # Scaled from the manual's picture by the CR2354 battery in the open door, which is 23 mm
        # across: the door reaches 32, good to about 3 mm. The rest is room for fingers.
        needs=Needs(
            above=1.5 * INCH,
            why="its battery door",
            source=_ADC + "manuals/c0userm/ch3.pdf, page 3-10",
        ),
        clip=9.2,
        note="9.2 below is the plug of the 24 VDC supply.",
    ),
    RailPart(
        "C2-03CPU",
        width=53.5,
        above=44.3,
        below=40.7,
        depth=81.2,  # 75.0, plus the RS-485 plug, less the part behind the rail's face (scaled)
        rail="scaled",
        what="CLICK PLUS PLC",
        source=_2D.format("C2-03CPU"),
        gaps=replace(_CLICK_GAPS, source=_ADC + "manuals/c2userm/ch3.pdf, pages 3-18 and 3-19"),
        # The antenna reaches 32.3, which is printed. The rest is room for fingers.
        needs=Needs(
            above=1.5 * INCH,
            why="its antenna and battery holder",
            source=_2D.format("C2-03CPU"),
        ),
        clip=9.5,
        note="The drawing's centerline is halfway between the screw holes. The rail is 1.8 lower. "
        "The battery holder lifts out of the top, about 26 high, so the antenna's space covers it. "
        "9.5 below is the plug of the 24 VDC supply.",
    ),
    RailPart(
        "C0-04THM",
        width=27.0,
        above=44.3,
        below=40.7,
        depth=81.0,  # 75.0 + 9.5 overall. The part behind the rail's face is scaled.
        rail="scaled",
        what="CLICK temperature input module",
        source=_2D.format("C0-04THM"),
        gaps=_CLICK_GAPS,
        clip=4.0,
    ),
    RailPart(
        "KN-T12GRY",
        width=5.0,
        above=20.8,
        below=23.4,
        depth=36.9,  # 42.5 overall. The part behind the rail's face is scaled.
        rail="scaled",
        what="Terminal block",
        source=_2D.format("KN-T12GRY"),
        terminal=True,
        cover=Cover("KN-ECT6GRY", 1.3, _2D.format("KN-ECT6GRY")),
        ends="KN-EB3",
        note="Drawn with its sprung foot down. It can go on the rail either way up.",
    ),
    RailPart(
        "KN-EB3",
        width=8.0,
        above=19.6,
        below=25.5,
        depth=22.5,  # 28.9 overall. The part behind the rail's face is scaled.
        rail="scaled",
        what="End bracket",
        source=_2D.format("KN-EB3"),
        bracket=True,
        note="The drawing doesn't say which end is up. This assumes that the screw is down.",
    ),
    RailPart(
        "KPR-SCE-24VACDC-1",
        width=6.0,
        above=49.3,
        below=41.2,
        depth=79.1,  # 85.4 overall. The part behind the rail's face is scaled.
        rail="scaled",
        what="Interface relay, 24 V",
        source=_2D.format("KPR-SCE-24VACDC-1"),
        note="The drawing doesn't say which end is up. This assumes the sprung foot is down.",
    ),
    RailPart(
        "RS4N-DE",
        width=34.0,
        above=33.3,
        below=35.7,
        depth=28.3,
        rail="scaled",
        what="Relay module, 4 relays",
        source=_2D.format("RS4N-DE"),
        clip=8.0,
        note="Without the two screw tabs, which reach 8.0 past the body at each end.",
    ),
    RailPart(
        "ZL-RTB20",
        width=67.0,
        above=43.3,
        below=43.5,
        depth=45.3,  # 52.8 to the back of the 35 x 7.5 rail, less 7.5
        rail="scaled",
        what="ZIPLink terminal module",
        source=_2D.format("ZL-RTB20"),
        # 12.7 is printed, as "Cable/Wire Clearance: Required". 19 is the plug of a ZL-C0-CBL20,
        # scaled by its 3.0 mm pins, and good to about 4 mm. A built panel shows 15 to 19.
        needs=Needs(
            above=19.0,
            below=12.7,
            why="its cable and wires",
            source=_ADC
            + "manuals/ziplinks_10_18/specsheets/ZL-RTB20_ZL-RTB40.pdf; "
            + _2D.format("ZL-C0-CBL20"),
        ),
        note="The drawing's labels for the 35 mm and 32 mm rails are swapped: the rail labeled "
        "35 mm is 32 mm wide as drawn.",
    ),
    RailPart(
        "SC-E04P-24VAC",
        width=43.0,
        above=44.5,
        below=35.5,
        depth=76.0,  # 91 on a rail 15 high
        rail="worked out",
        what="Contactor",
        source=_FUJI + ", page tMRC-57",
    ),
    RailPart(
        "SC-E04P-24VAC+SZ-A11T+TK26E",
        width=53.0,
        above=44.5,
        below=80.6,
        depth=107.0,  # 76, plus 28 for the auxiliary block and about 3 for its actuator
        rail="scaled",
        what="Contactor, auxiliary block and overload",
        source=f"{_FUJI}, pages tMRC-57 and tMRC-59; {_2D.format('TK26E-005')}",
        heat=True,
        note="Fuji doesn't draw the contactor and the overload together. The body of the contactor "
        "ends 30.5 below the rail (scaled), and the overload adds its 50.1.",
    ),
)

_PANEL_PARTS = (
    PanelPart(
        "PH50MLI",
        width=82.6,
        height=135.1,
        depth=111.0,
        holes=(66.8, 63.5),
        slot=(5.6, 11.2),
        what="Transformer",
        source=_ADC + "specs/oldspec/hpsxformers480240mli_2026_09_23.pdf, page tTXF-11",
        heat=True,
        note="With both finger guards. It is 103.1 high and 90.4 deep without them. The maker's 3D "
        "model shows the slots centered on the body without guards. We take the guards as even.",
    ),
)

PARTS: dict[str, RailPart | PanelPart] = {p.part: p for p in (*_RAIL_PARTS, *_PANEL_PARTS)}


@dataclass(frozen=True)
class PlateSize:
    """A back panel that a maker sells. Each bolt is `bolt` in from both edges of its corner."""

    part: str
    width: float
    height: float
    bolt: float
    hole: float  # diameter
    source: str


_PLATES = (
    PlateSize(
        "NP2424",
        width=21 * INCH,
        height=21 * INCH,
        bolt=0.88 * INCH,
        hole=0.56 * INCH,
        source=_2D.format("NP2424"),
    ),
    PlateSize(
        "NP2016",
        width=13 * INCH,
        height=17 * INCH,
        bolt=0.88 * INCH,
        hole=0.56 * INCH,
        source=_2D.format("NP2016"),
    ),
)

PLATES: dict[str, PlateSize] = {p.part: p for p in _PLATES}
