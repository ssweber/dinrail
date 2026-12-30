"""The generic types: what a kind of part is like, with no maker and no size.

You give the size, because a typical one would be built from. In inches, or with `units="mm"`:

    from dinrail import *
    from dinrail.hardware.generic import Relay, ScrewedDown

    K = Relay("MY-RELAY", width=1.1, height=3.1, center=1.4)

    with BackPanel(width=20, height=20) as panel:
        with dinrail():
            device("K1", part=K)

`center` is from the top of the part down to the middle of the rail. Without it, dinrail puts the rail
halfway up the part, and the sheet says to check it. Everything else is optional. A part number is
too, so you can lay out a panel before you choose its parts.

A part in the door has a `cutout` instead: a diameter, or a width and a height.

A type knows how its parts behave: a contactor gives off heat, modules lock onto each other, and a
terminal block keeps its own distance to a duct. It also knows how they look, in a few light lines
that stretch to the size. `heat=`, `locks=`, `what=` and `look=` change that for one part, and
`look=""` is a plain box. A look isn't the real part, so don't count or measure anything on it. For
a type of your own, subclass one of these:

    class SafetyRelay(Relay):
        what = "Safety relay"

A shop keeps its parts in a Python file and imports them. `dinrail.hardware.automationdirect` is an
example of such a file, and it uses only the names in this module.
"""

from __future__ import annotations

from typing import Literal, Unpack

from .._parts import (
    Cover,
    Gaps,
    InDoor,
    Needs,
    OnRail,
    PanelOptions,
    RailOptions,
    ScrewedDown,
    ways_of,
)

__all__ = [
    "Breaker",
    "Contactor",
    "Controller",
    "Cover",
    "Disconnect",
    "Drive",
    "EndBracket",
    "EthernetSwitch",
    "Fuse",
    "Gaps",
    "Hmi",
    "InDoor",
    "Lock",
    "MotorProtector",
    "Needs",
    "OnRail",
    "Overload",
    "PilotLight",
    "Plc",
    "PlcCard",
    "PowerBlock",
    "PowerSupply",
    "PushButton",
    "Relay",
    "ScrewedDown",
    "Selector",
    "Starter",
    "Terminal",
    "Timer",
    "Transformer",
]


# ---- On a rail ----


class Breaker(OnRail):
    """A circuit breaker, with `poles`."""

    what = "Circuit breaker"
    look = "breaker"

    def __init__(self, part: str = "", *, poles: int = 1, **options: Unpack[RailOptions]) -> None:
        super().__init__(part, **options)
        self.ways = ways_of(self, "poles", poles)


class Fuse(OnRail):
    """A fuse holder, with `poles`."""

    what = "Fuse holder"
    look = "fuse"

    def __init__(self, part: str = "", *, poles: int = 1, **options: Unpack[RailOptions]) -> None:
        super().__init__(part, **options)
        self.ways = ways_of(self, "poles", poles)


class PowerSupply(OnRail):
    """A DC power supply. It doesn't count as a part that gives off heat, because makers of PLCs sell
    supplies that clip onto the PLC. `heat=True` changes that for a hot one.
    """

    what = "Power supply"
    look = "power supply"


class Plc(OnRail):
    """A PLC. It and its cards have the same `locks`, so they lock onto each other, with no gap
    between them. Give each family its own if a panel has two.
    """

    what = "PLC"
    look = "plc"
    locks = "PLC"


class PlcCard(Plc):
    what = "PLC card"
    look = "plc card"


class Relay(OnRail):
    what = "Relay"
    look = "relay"


class Timer(Relay):
    what = "Timer relay"
    look = "timer"


class Contactor(OnRail):
    what = "Contactor"
    look = "contactor"
    heat = True


class Overload(OnRail):
    what = "Overload relay"
    look = "overload"
    heat = True


class MotorProtector(OnRail):
    """A manual motor starter: a breaker with a knob, and the overload built in."""

    what = "Motor protector"
    look = "motor protector"
    heat = True


class Starter(OnRail):
    """A contactor with its overload below it, as one part."""

    what = "Motor starter"
    look = "starter"
    heat = True


class Terminal(OnRail):
    """One terminal block. `device(count=)` puts several under one tag, and `cover` closes them."""

    what = "Terminal block"
    look = "terminal"
    terminal = True


class EthernetSwitch(OnRail):
    """An Ethernet switch, with `ports`."""

    what = "Ethernet switch"
    look = "ethernet switch"

    def __init__(self, part: str = "", *, ports: int = 5, **options: Unpack[RailOptions]) -> None:
        super().__init__(part, **options)
        self.ways = ways_of(self, "ports", ports)


class EndBracket(OnRail):
    """What holds devices in place. `BackPanel(brackets=)` takes one of these too."""

    what = "End bracket"
    bracket = True


# ---- Screwed to the panel ----


class Transformer(ScrewedDown):
    what = "Transformer"
    look = "transformer"
    heat = True


class Drive(ScrewedDown):
    what = "Drive"
    look = "drive"
    heat = True


class Disconnect(ScrewedDown):
    what = "Disconnect"
    look = "disconnect"


class PowerBlock(ScrewedDown):
    """A power distribution block, with `poles`."""

    what = "Power distribution block"
    look = "power block"

    def __init__(self, part: str = "", *, poles: int = 3, **options: Unpack[PanelOptions]) -> None:
        super().__init__(part, **options)
        self.ways = ways_of(self, "poles", poles)


# ---- In the door ----


class Hmi(InDoor):
    what = "HMI"
    look = "hmi"


class Controller(InDoor):
    """A PID controller, or a panel meter."""

    what = "Controller"
    look = "controller"


class PushButton(InDoor):
    what = "Pushbutton"
    look = "pushbutton"


class Selector(InDoor):
    what = "Selector switch"
    look = "selector"


class PilotLight(InDoor):
    what = "Pilot light"
    look = "pilot light"


class Lock(InDoor):
    """A lock or a latch of the door. Without a `cutout`, it comes with the enclosure: other devices
    keep clear of it, and it isn't in the lists. `body` is the space that its latch turns in.
    """

    what = "Door lock"
    look = "lock"
    lock = True

    def __init__(
        self,
        part: str = "",
        *,
        width: float,
        height: float,
        cutout: float | tuple[float, float] | None = None,
        depth: float | None = None,
        body: tuple[float, float] | None = None,
        units: Literal["in", "mm"] = "in",
        what: str | None = None,
        look: str | None = None,
        gaps: Gaps | None = None,
        source: str = "",
        note: str = "",
    ) -> None:
        face = width if width == height else (width, height)
        super().__init__(
            part,
            width=width,
            height=height,
            cutout=face if cutout is None else cutout,
            depth=depth,
            body=body,
            units=units,
            what=what,
            look=look,
            gaps=gaps,
            source=source,
            note=note,
        )
        self.with_door = cutout is None
