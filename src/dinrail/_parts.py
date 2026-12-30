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
    bracket: bool = False  # an end bracket. No wire goes to it, so it asks for no space.
    heat: bool = False
    kind: str = ""  # parts of one kind share a pair of end brackets. "" is a kind of its own.
    locks: str = ""  # modules that lock onto each other share this, and have no gap between them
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
    holes: tuple[tuple[float, float], ...]  # their centers, from the top left corner of the body
    slot: tuple[float, float]  # wide and high. The same twice is a round hole.
    source: str
    gaps: Gaps = field(default_factory=Gaps)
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
_P1_GAPS = Gaps(
    beside=2 * INCH,
    duct=3 * INCH,
    door=2 * INCH,
    source=_ADC + "manuals/p1userm/p1userm.pdf, page 5-14",
)
_AMC_GAPS = replace(_P1_GAPS, source=_ADC + "specs/ps-amc.pdf, page 5")
_DINNECTOR = _ADC + "specs/dinendbkts.pdf"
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
        kind="breaker",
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
        locks="CLICK",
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
        locks="CLICK",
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
        locks="CLICK",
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
        kind="relay",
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
        kind="relay",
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
        kind="contactor",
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
        kind="contactor",
        source=f"{_FUJI}, pages tMRC-57 and tMRC-59; {_2D.format('TK26E-005')}",
        heat=True,
        note="Fuji doesn't draw the contactor and the overload together. The body of the contactor "
        "ends 30.5 below the rail (scaled), and the overload adds its 50.1.",
    ),
    RailPart(
        "DN-EB35",
        width=9.0,
        above=29.0,
        below=29.0,
        depth=36.0,
        rail="worked out",  # 58 high, and the same on both sides of its screw
        what="End bracket",
        source=_DINNECTOR + ", page tTBL-133",
        bracket=True,
    ),
    RailPart(
        "DN-TL14-A",
        width=5.0,
        above=35.7,
        below=42.9,
        depth=47.6,  # 53.9 overall. The part behind the rail's face is scaled.
        rail="scaled",
        what="Terminal block, 3 levels",
        source=_2D.format("DN-TL14-A"),
        terminal=True,
        cover=Cover("DN-EC14", 1.5, _DINNECTOR + ", page tTBL-135"),
        note="Drawn with its sprung foot down. It can go on the rail either way up.",
    ),
    RailPart(
        "DN-Q12B-2-2-A",
        width=5.0,
        above=43.7,
        below=43.8,
        depth=28.5,
        rail="scaled",  # the rail is in the middle of the 87.5
        what="Terminal block, blue",
        source=_2D.format("DN-Q12B-2-2-A"),
        terminal=True,
        cover=Cover("DN-QEC12-2-2", 1.5, _DINNECTOR + ", page tTBL-135"),
    ),
    RailPart(
        "DN-QG12-2-2",
        width=5.0,
        above=43.7,
        below=43.8,
        depth=28.5,
        rail="scaled",
        what="Terminal block, ground",
        source=_ADC + "specs/screwlessdingnd.pdf, page tTBL-124",
        terminal=True,
        note="It takes the same end cover as the DN-Q12B-2-2-A, and closes a group of those.",
    ),
    RailPart(
        "DN-G10",
        width=7.0,
        above=29.0,
        below=29.0,
        depth=36.5,
        rail="worked out",  # 58 high, and the same on both sides
        what="Terminal block, ground",
        source=_2D.format("DN-G10"),
        terminal=True,
    ),
    RailPart(
        "DN-F10MN",
        width=10.4,
        above=32.9,
        below=34.9,
        depth=44.0,  # 49.5 overall. The part behind the rail's face is scaled.
        rail="scaled",
        what="Fuse holder",
        source=_2D.format("DN-F10MN"),
        terminal=True,
        note="The drawing doesn't say which end is up. This assumes that the lever is up.",
    ),
    RailPart(
        "787-1668-106-000",
        width=42.0,
        above=63.5,
        below=63.5,
        depth=146.9,  # 154.9 overall, less the 8.0 that reaches behind the rail's face
        rail="printed",
        what="Electronic circuit breaker, 8 channels",
        source=_2D.format("787-1668-106-000"),
    ),
    RailPart(
        "PSB24-120S",
        width=50.0,
        above=60.5,
        below=60.5,
        depth=118.0,  # 116.0, plus about 2 between the body and the rail's face (scaled)
        rail="printed",
        what="Power supply, 24 VDC",
        source=_2D.format("PSB24-120S"),
        gaps=Gaps(
            above=50,
            below=50,
            beside=20,
            source=_ADC + "manuals/psxinstall/psb24-120s.pdf, page 1",
        ),
        heat=True,
        clip=5.0,
    ),
    RailPart(
        "011419-00",
        width=33.0,
        above=30.8,
        below=30.2,
        depth=35.1,
        rail="printed",
        what="Thermostat",
        source=_2D.format("011419-00"),
    ),
    RailPart(
        "FAZ-C20/3-NA",
        width=53.1,
        above=52.5,
        below=52.5,
        depth=67.5,  # 73.0 overall, less the 5.5 that reaches behind the rail's face
        rail="scaled",
        what="Circuit breaker, 3-pole, 20 A",
        kind="breaker",
        source=_2D.format("FAZ-C20-3-NA"),
    ),
    RailPart(
        "FAZ-C5/2-NA",
        width=35.4,
        above=52.5,
        below=52.5,
        depth=67.5,
        rail="scaled",
        what="Circuit breaker, 2-pole, 5 A",
        kind="breaker",
        source=_2D.format("FAZ-C5-2-NA"),
    ),
    RailPart(
        "SE2-SW5U",
        width=29.6,
        above=60.0,
        below=54.5,
        depth=70.5,  # 68.0, plus about 2.5 between the body and the rail's face (scaled)
        rail="printed",
        what="Ethernet switch, 5 ports",
        source=_2D.format("SE2-SW5U"),
        note="Without the 2.0 that a terminal reaches above the body.",
    ),
    RailPart(
        "MOSAIC-M1",
        width=22.6,
        above=56.8,
        below=56.8,
        depth=106.8,  # 113.6 overall. The part behind the rail's face is scaled.
        rail="printed",
        what="Safety controller",
        source=_2D.format("MOSAIC-M1"),
        locks="MOSAIC",
        note="With its plugs. The body reaches 49.5.",
    ),
    RailPart(
        "MOSAIC-MOR4S8",
        width=22.6,
        above=56.8,
        below=56.8,
        depth=106.8,
        rail="printed",
        what="Safety relay module",
        source=_2D.format("MOSAIC-MOR4S8"),
        locks="MOSAIC",
    ),
    RailPart(
        "PS-AMC4",
        width=196.2,
        above=50.2,
        below=50.2,
        depth=53.1,  # 57.4 overall. The part behind the rail's face is scaled.
        rail="scaled",
        what="Motion controller, 4 axes",
        source=_2D.format("PS-AMC4"),
        gaps=_AMC_GAPS,
        clip=14.4,
        note="Without the four screw tabs, which reach 14.4 past the body at the top and the bottom. "
        "129.1 is printed over the tabs.",
    ),
    RailPart(
        "P1-RX",
        width=23.1,
        above=36.9,
        below=40.1,
        depth=85.8,  # 90.6 overall. The part behind the rail's face is scaled.
        rail="scaled",
        what="Remote I/O base controller",
        source=_2D.format("P1-RX"),
        gaps=_P1_GAPS,
        locks="P1000",
        clip=6.7,
        note="Without the screw tab, which reaches 8.9 above the body.",
    ),
    *(
        RailPart(
            name,
            width=17.2,
            above=36.9,
            below=40.1,
            depth=77.8,
            rail="scaled",
            what=what,
            source=_2D.format(name),
            gaps=_P1_GAPS,
            locks="P1000",
            clip=6.7,
            note="The body is as high as that of the P1-RX, which prints 77.0. The plug to the next "
            "module reaches into it, so the width is that of the body.",
        )
        for name, what in (
            ("P1-15CDD2", "Digital input and output module"),
            ("P1-4ADL2DAL-1", "Analog input and output module"),
        )
    ),
)


def _corners(width: float, height: float, across: float, down: float) -> tuple:
    """Four holes, centered on the body."""
    x, y = (width - across) / 2, (height - down) / 2
    return tuple((i, j) for j in (y, y + down) for i in (x, x + across))


_PANEL_PARTS = (
    PanelPart(
        "PH50MLI",
        width=82.6,
        height=135.1,
        depth=111.0,
        holes=_corners(82.6, 135.1, across=66.8, down=63.5),
        slot=(5.6, 11.2),
        what="Transformer",
        source=_ADC + "specs/oldspec/hpsxformers480240mli_2026_09_23.pdf, page tTXF-11",
        heat=True,
        note="With both finger guards. It is 103.1 high and 90.4 deep without them. The maker's 3D "
        "model shows the slots centered on the body without guards. We take the guards as even.",
    ),
    PanelPart(
        "BW125JAGU-3P040SB",
        width=90.0,
        height=171.0,
        depth=95.0,
        holes=((29.9, 19.5), (60.1, 151.5)),  # 30.2 across and 132 down, centered
        slot=(4.5, 4.5),
        what="Molded case circuit breaker, 40 A",
        source=_2D.format("BW125JAGU-3P040SB"),
        note="Without the insulation barriers, which reach 50 above and below, and come off.",
    ),
    PanelPart(
        "SV2A-2075+SV2-CM-MODTCP",
        width=71.0,
        height=180.0,
        depth=180.0,
        holes=((44.5, 5.5), (8.2, 177.9)),  # the 5.5 from the top is scaled
        slot=(5.0, 5.0),
        what="Servo drive with its Ethernet module",
        source=f"{_2D.format('SV2A-2075')}; {_2D.format('SV2-CM-MODTCP')}",
        gaps=Gaps(
            above=100,
            below=80,
            beside=20,  # between drives, for 50 C with a communication module
            duct=50,
            door=50,
            source=_ADC + "manuals/sureservo2manual/ch2.pdf, page 2-4",
        ),
        heat=True,
        note="The drive is 50.0 wide, and the module adds its 21.0 on the right.",
    ),
)

END_BRACKET = "KN-EB3"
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
