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

A type knows how its parts behave: a contactor gives off heat, modules lock onto each other, and a
terminal block keeps its own distance to a duct. `heat=`, `locks=` and `what=` change that for one
part. For a type of your own, subclass one of these:

    class TimerRelay(Relay):
        what = "Timer relay"

A shop keeps its parts in a Python file and imports them. `dinrail.hardware.automationdirect` is an
example of such a file, and it uses only the names in this module.
"""

from __future__ import annotations

from .._parts import Cover, Gaps, Needs, OnRail, ScrewedDown

__all__ = [
    "Breaker",
    "Contactor",
    "Cover",
    "Disconnect",
    "Drive",
    "EndBracket",
    "FuseHolder",
    "Gaps",
    "Needs",
    "OnRail",
    "Overload",
    "PlcModule",
    "PowerSupply",
    "Relay",
    "ScrewedDown",
    "TerminalBlock",
    "Transformer",
]


# ---- On a rail ----


class Breaker(OnRail):
    what = "Circuit breaker"


class FuseHolder(OnRail):
    what = "Fuse holder"


class PowerSupply(OnRail):
    what = "Power supply"
    heat = True


class Contactor(OnRail):
    """A contactor, alone or with its overload and auxiliary blocks as one part."""

    what = "Contactor"
    heat = True


class Overload(OnRail):
    what = "Overload relay"
    heat = True


class Relay(OnRail):
    what = "Relay"


class PlcModule(OnRail):
    """A PLC or one of its modules. Those with the same `locks` lock onto each other, so they have
    no gap between them. Give each family its own if a panel has two.
    """

    what = "PLC module"
    locks = "PLC"


class TerminalBlock(OnRail):
    """One terminal block. `device(count=)` puts several under one tag, and `cover` closes them."""

    what = "Terminal block"
    terminal = True


class EndBracket(OnRail):
    """What holds devices in place. `BackPanel(brackets=)` takes one of these too."""

    what = "End bracket"
    bracket = True


# ---- Screwed to the panel ----


class Transformer(ScrewedDown):
    what = "Transformer"
    heat = True


class Drive(ScrewedDown):
    what = "Drive"
    heat = True


class Disconnect(ScrewedDown):
    what = "Disconnect"
