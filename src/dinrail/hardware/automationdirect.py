"""Parts that AutomationDirect sells: those of the examples, with their sizes.

A shop writes its own parts the same way, in a file of its own. These use only the names of
`dinrail.hardware.generic`, and dinrail treats them like any others.

Never type a size from memory. Read it from the maker's drawing and cite it in `source`. `center_from`
says how the rail's position is known:

- "printed": the drawing dimensions it.
- "worked out": it follows from printed dimensions.
- "scaled": measured on the drawing's own lines, after checking the scale against a printed
  dimension. Good to about 0.5 mm.
"""

from __future__ import annotations

from dataclasses import replace

from .generic import (
    Breaker,
    Contactor,
    Controller,
    Cover,
    Disconnect,
    Drive,
    EndBracket,
    EthernetSwitch,
    Gaps,
    Hmi,
    Needs,
    OnRail,
    Plc,
    PlcCard,
    PowerSupply,
    PushButton,
    Relay,
    Starter,
    Terminal,
    Transformer,
)

INCH = 25.4
_ADC = "https://cdn.automationdirect.com/static/"
_2D = _ADC + "drawings/2d/{}.pdf"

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

_ON_RAIL = (
    Breaker(
        "GMCB-3D-1",
        poles=3,
        units="mm",
        width=54.4,
        height=81.0,
        center=41.2,
        depth=73.7,  # 79.2 overall, less the 5.5 that reaches behind the rail's face
        center_from="scaled",
        what="Circuit breaker, 3-pole",
        source=_2D.format("GMCB-3D-1"),
        clip=6.3,
    ),
    PowerSupply(
        "PSR-24-120-3",
        units="mm",
        width=38.0,
        height=124.0,
        center=63.5,
        depth=125.0,
        center_from="printed",
        what="Power supply, 24 VDC",
        source=_2D.format("PSR-24-120-3"),
        gaps=_PSR_GAPS,
        clip=5.0,
    ),
    Plc(
        "C0-10DD2E-D",
        units="mm",
        width=53.5,
        height=85.0,
        center=44.4,
        depth=80.8,  # 75.0 + 9.4 overall. The part behind the rail's face is scaled.
        center_from="scaled",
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
    Plc(
        "C2-03CPU",
        units="mm",
        width=53.5,
        height=85.0,
        center=44.3,
        depth=81.2,  # 75.0, plus the RS-485 plug, less the part behind the rail's face (scaled)
        center_from="scaled",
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
    *(
        PowerSupply(
            name,
            units="mm",
            width=34.9,
            height=85.0,
            center=44.3,
            depth=85.0,  # 75.0 + 13.5 overall. The part behind the rail's face is scaled.
            center_from="scaled",
            what=f"CLICK power supply, {amps} A",
            locks="CLICK",  # "designed to attach to the left side of the CLICK PLC case", page 3-16
            source=_2D.format(name.lower()),
            gaps=_CLICK_GAPS,
            clip=4.0,
        )
        for name, amps in (("C0-00AC", "0.5"), ("C0-01AC", "1.3"))
    ),
    PlcCard(
        "C0-04THM",
        units="mm",
        width=27.0,
        height=85.0,
        center=44.3,
        depth=81.0,  # 75.0 + 9.5 overall. The part behind the rail's face is scaled.
        center_from="scaled",
        what="CLICK temperature input module",
        locks="CLICK",
        source=_2D.format("C0-04THM"),
        gaps=_CLICK_GAPS,
        clip=4.0,
    ),
    Terminal(
        "KN-T12GRY",
        units="mm",
        width=5.0,
        height=44.2,
        center=20.8,
        depth=36.9,  # 42.5 overall. The part behind the rail's face is scaled.
        center_from="scaled",
        source=_2D.format("KN-T12GRY"),
        cover=Cover("KN-ECT6GRY", 1.3, _2D.format("KN-ECT6GRY")),
        note="Drawn with its sprung foot down. It can go on the rail either way up.",
    ),
    EndBracket(
        "KN-EB3",
        units="mm",
        width=8.0,
        height=45.1,
        center=19.6,
        depth=22.5,  # 28.9 overall. The part behind the rail's face is scaled.
        center_from="scaled",
        source=_2D.format("KN-EB3"),
        note="The drawing doesn't say which end is up. This assumes that the screw is down.",
    ),
    Relay(
        "KPR-SCE-24VACDC-1",
        units="mm",
        width=6.0,
        height=90.5,
        center=49.3,
        depth=79.1,  # 85.4 overall. The part behind the rail's face is scaled.
        center_from="scaled",
        what="Interface relay, 24 V",
        source=_2D.format("KPR-SCE-24VACDC-1"),
        note="The drawing doesn't say which end is up. This assumes the sprung foot is down.",
    ),
    Relay(
        "RS4N-DE",
        units="mm",
        width=34.0,
        height=69.0,
        center=33.3,
        depth=28.3,
        center_from="scaled",
        what="Relay module, 4 relays",
        source=_2D.format("RS4N-DE"),
        clip=8.0,
        note="Without the two screw tabs, which reach 8.0 past the body at each end.",
    ),
    OnRail(
        "ZL-RTB20",
        units="mm",
        width=67.0,
        height=86.8,
        center=43.3,
        depth=45.3,  # 52.8 to the back of the 35 x 7.5 rail, less 7.5
        center_from="scaled",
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
    Contactor(
        "SC-E04P-24VAC",
        units="mm",
        width=43.0,
        height=80.0,
        center=44.5,
        depth=76.0,  # 91 on a rail 15 high
        center_from="worked out",
        source=_FUJI + ", page tMRC-57",
    ),
    Starter(
        "SC-E04P-24VAC+SZ-A11T+TK26E",
        units="mm",
        width=53.0,
        height=125.1,
        center=44.5,
        depth=107.0,  # 76, plus 28 for the auxiliary block and about 3 for its actuator
        center_from="scaled",
        what="Contactor, auxiliary block and overload",
        source=f"{_FUJI}, pages tMRC-57 and tMRC-59; {_2D.format('TK26E-005')}",
        note="Fuji doesn't draw the contactor and the overload together. The body of the contactor "
        "ends 30.5 below the rail (scaled), and the overload adds its 50.1.",
    ),
    EndBracket(
        "DN-EB35",
        units="mm",
        width=9.0,
        height=58.0,
        center=29.0,
        depth=36.0,
        center_from="worked out",  # 58 high, and the same on both sides of its screw
        source=_DINNECTOR + ", page tTBL-133",
    ),
    Terminal(
        "DN-TL14-A",
        units="mm",
        width=5.0,
        height=78.6,
        center=35.7,
        depth=47.6,  # 53.9 overall. The part behind the rail's face is scaled.
        center_from="scaled",
        what="Terminal block, 3 levels",
        source=_2D.format("DN-TL14-A"),
        cover=Cover("DN-EC14", 1.5, _DINNECTOR + ", page tTBL-135"),
        note="Drawn with its sprung foot down. It can go on the rail either way up.",
    ),
    Terminal(
        "DN-Q12B-2-2-A",
        units="mm",
        width=5.0,
        height=87.5,
        center=43.7,
        depth=28.5,
        center_from="scaled",  # the rail is in the middle of the 87.5
        what="Terminal block, blue",
        source=_2D.format("DN-Q12B-2-2-A"),
        cover=Cover("DN-QEC12-2-2", 1.5, _DINNECTOR + ", page tTBL-135"),
    ),
    Terminal(
        "DN-QG12-2-2",
        units="mm",
        width=5.0,
        height=87.5,
        center=43.7,
        depth=28.5,
        center_from="scaled",
        what="Terminal block, ground",
        source=_ADC + "specs/screwlessdingnd.pdf, page tTBL-124",
        note="It takes the same end cover as the DN-Q12B-2-2-A, and closes a group of those.",
    ),
    Terminal(
        "DN-G10",
        units="mm",
        width=7.0,
        height=58.0,
        center=29.0,
        depth=36.5,
        center_from="worked out",  # 58 high, and the same on both sides
        what="Terminal block, ground",
        source=_2D.format("DN-G10"),
    ),
    Terminal(
        "DN-F10MN",
        look="fuse",
        units="mm",
        width=10.4,
        height=67.8,
        center=32.9,
        depth=44.0,  # 49.5 overall. The part behind the rail's face is scaled.
        center_from="scaled",
        what="Fuse holder",
        source=_2D.format("DN-F10MN"),
        note="The drawing doesn't say which end is up. This assumes that the lever is up.",
    ),
    OnRail(
        "787-1668-106-000",
        units="mm",
        width=42.0,
        height=127.0,
        center=63.5,
        depth=146.9,  # 154.9 overall, less the 8.0 that reaches behind the rail's face
        center_from="printed",
        what="Electronic circuit breaker, 8 channels",
        source=_2D.format("787-1668-106-000"),
    ),
    PowerSupply(
        "PSB24-120S",
        units="mm",
        width=50.0,
        height=121.0,
        center=60.5,
        depth=118.0,  # 116.0, plus about 2 between the body and the rail's face (scaled)
        center_from="printed",
        what="Power supply, 24 VDC",
        source=_2D.format("PSB24-120S"),
        gaps=Gaps(
            above=50,
            below=50,
            beside=20,
            source=_ADC + "manuals/psxinstall/psb24-120s.pdf, page 1",
        ),
        clip=5.0,
    ),
    OnRail(
        "011419-00",
        look="timer",
        units="mm",
        width=33.0,
        height=61.0,
        center=30.8,
        depth=35.1,
        center_from="printed",
        what="Thermostat",
        source=_2D.format("011419-00"),
    ),
    Breaker(
        "FAZ-C20/3-NA",
        poles=3,
        units="mm",
        width=53.1,
        height=105.0,
        center=52.5,
        depth=67.5,  # 73.0 overall, less the 5.5 that reaches behind the rail's face
        center_from="scaled",
        what="Circuit breaker, 3-pole, 20 A",
        source=_2D.format("FAZ-C20-3-NA"),
    ),
    Breaker(
        "FAZ-C5/2-NA",
        poles=2,
        units="mm",
        width=35.4,
        height=105.0,
        center=52.5,
        depth=67.5,
        center_from="scaled",
        what="Circuit breaker, 2-pole, 5 A",
        source=_2D.format("FAZ-C5-2-NA"),
    ),
    EthernetSwitch(
        "SE2-SW5U",
        ports=5,
        units="mm",
        width=29.6,
        height=114.5,
        center=60.0,
        depth=70.5,  # 68.0, plus about 2.5 between the body and the rail's face (scaled)
        center_from="printed",
        what="Ethernet switch, 5 ports",
        source=_2D.format("SE2-SW5U"),
        note="Without the 2.0 that a terminal reaches above the body.",
    ),
    Plc(
        "MOSAIC-M1",
        units="mm",
        width=22.6,
        height=113.6,
        center=56.8,
        depth=106.8,  # 113.6 overall. The part behind the rail's face is scaled.
        center_from="printed",
        what="Safety controller",
        source=_2D.format("MOSAIC-M1"),
        locks="MOSAIC",
        note="With its plugs. The body reaches 49.5.",
    ),
    PlcCard(
        "MOSAIC-MOR4S8",
        units="mm",
        width=22.6,
        height=113.6,
        center=56.8,
        depth=106.8,
        center_from="printed",
        what="Safety relay module",
        source=_2D.format("MOSAIC-MOR4S8"),
        locks="MOSAIC",
    ),
    OnRail(
        "PS-AMC4",
        look="plc",
        units="mm",
        width=196.2,
        height=100.4,
        center=50.2,
        depth=53.1,  # 57.4 overall. The part behind the rail's face is scaled.
        center_from="scaled",
        what="Motion controller, 4 axes",
        source=_2D.format("PS-AMC4"),
        gaps=_AMC_GAPS,
        clip=14.4,
        note="Without the four screw tabs, which reach 14.4 past the body at the top and the bottom. "
        "129.1 is printed over the tabs.",
    ),
    Plc(
        "P1-RX",
        units="mm",
        width=23.1,
        height=77.0,
        center=36.9,
        depth=85.8,  # 90.6 overall. The part behind the rail's face is scaled.
        center_from="scaled",
        what="Remote I/O base controller",
        source=_2D.format("P1-RX"),
        gaps=_P1_GAPS,
        locks="P1000",
        clip=6.7,
        note="Without the screw tab, which reaches 8.9 above the body.",
    ),
    *(
        PlcCard(
            name,
            units="mm",
            width=17.2,
            height=77.0,
            center=36.9,
            depth=77.8,
            center_from="scaled",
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


_SCREWED_DOWN = (
    Transformer(
        "PH50MLI",
        units="mm",
        width=82.6,
        height=135.1,
        depth=111.0,
        holes=_corners(82.6, 135.1, across=66.8, down=63.5),
        hole=(5.6, 11.2),
        source=_ADC + "specs/oldspec/hpsxformers480240mli_2026_09_23.pdf, page tTXF-11",
        note="With both finger guards. It is 103.1 high and 90.4 deep without them. The maker's 3D "
        "model shows the slots centered on the body without guards. We take the guards as even.",
    ),
    Disconnect(
        "BW125JAGU-3P040SB",
        units="mm",
        width=90.0,
        height=171.0,
        depth=95.0,
        holes=((29.9, 19.5), (60.1, 151.5)),  # 30.2 across and 132 down, centered
        hole=4.5,
        what="Molded case circuit breaker, 40 A",
        source=_2D.format("BW125JAGU-3P040SB"),
        note="Without the insulation barriers, which reach 50 above and below, and come off.",
    ),
    Drive(
        "SV2A-2075+SV2-CM-MODTCP",
        units="mm",
        width=71.0,
        height=180.0,
        depth=180.0,
        holes=((44.5, 5.5), (8.2, 177.9)),  # the 5.5 from the top is scaled
        hole=5.0,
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
        note="The drive is 50.0 wide, and the module adds its 21.0 on the right.",
    ),
)

_HOLE = _ADC + "specs/cents22mmpb.pdf, page 5: the plug for a hole that is left over"

_IN_DOOR = (
    Hmi(
        "CM5-T4W",
        units="mm",
        width=120.9,
        height=88.3,
        cutout=(102.1, 70.1),
        depth=27.1,
        what="C-more touch screen, 4 in",
        gaps=Gaps(
            behind=1.72 * INCH,
            source=_ADC + "manuals/cm5userm/ch4.pdf, page 4-11",
        ),
        source=_2D.format("CM5-T4W"),
        note="Its plugs reach further back than the 27.1, into the space behind it. The manual asks for "
        "4 in to its sides too, which dinrail doesn't check.",
    ),
    Controller(
        "SL4848-RR-D",
        units="mm",
        width=48.0,
        height=48.0,
        cutout=(45.0, 45.0),
        depth=80.0,
        what="SOLO temperature controller",
        source=f"{_ADC}drawings/SL4848-RR-D.pdf; {_ADC}specs/solosl4848.pdf, page tPTC-7",
        note="The cutout is 45.0 to 45.6. From center to center, keep 65 across and 60 down.",
    ),
    *(
        PushButton(
            name,
            units="mm",
            width=front,
            height=front,
            cutout=22.5,
            depth=depth,
            body=(29.8, high),
            what=what,
            source=f"{_2D.format(name)}; {_HOLE}",
        )
        for name, front, high, depth, what in (
            ("GCX1100", 29.5, 39.8, 45.0, "Pushbutton, black, 1 NO"),
            ("GCX3202-24L", 29.5, 40.0, 66.5, "Pushbutton with a green light, 24 V, 1 NO"),
            ("GCX3131", 40.0, 39.8, 45.5, "Mushroom pushbutton"),
        )
    ),
)

# The ice cube relays of the 78 series, each in its socket. The six coils of a series have one size,
# within 2 mm of depth. A socket has the same size without a relay number, for when that comes later.
# The depth is the socket, plus the relay with its test button, less what is behind the rail's face.
# That last one and the center are scaled. The holding clip has no printed size, and isn't in it.
_ICE_CUBES = tuple(
    Relay(
        name,
        units="mm",
        width=width,
        height=height,
        center=center,
        depth=round(socket_depth + relay_depth - behind, 1),
        clip=foot,
        center_from="scaled",
        what=what,
        socket="" if name == socket else socket,
        source=f"{_2D.format(socket)}; {_2D.format(relay)}; {_ADC}specs/78emrelaysselection.pdf",
    )
    for socket, relay, contacts, width, height, center, foot, socket_depth, relay_depth, behind in (
        ("781-1C-SKT", "781-1C-24D", "SPDT", 20.1, 67.6, 33.5, 5.1, 28.4, 42.0, 4.2),
        ("782-2C-SKT", "782-2C-24D", "DPDT", 29.7, 79.2, 39.6, 4.0, 29.2, 40.1, 4.3),
        ("783-3C-SKT", "783-3C-12D", "3PDT", 39.88, 79.0, 39.1, 5.1, 29.2, 40.8, 4.0),
        ("784-4C-SKT-1", "784-4C-12D", "4PDT", 49.8, 79.2, 39.2, 4.0, 29.5, 40.8, 4.2),
    )
    for name, what in (
        (socket, "Relay socket"),
        *(
            (f"{relay[:6]}-{coil}", f"Ice cube relay, {contacts}, {volts}")
            for coil, volts in (
                ("12D", "12 VDC"),
                ("24D", "24 VDC"),
                ("12A", "12 VAC"),
                ("24A", "24 VAC"),
                ("120A", "120 VAC"),
                ("240A", "240 VAC"),
            )
        ),
    )
)

PARTS = (*_ON_RAIL, *_ICE_CUBES, *_SCREWED_DOWN, *_IN_DOOR)
