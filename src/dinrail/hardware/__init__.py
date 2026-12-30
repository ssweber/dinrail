"""The parts that dinrail knows.

`generic` has the types, such as a relay or a transformer, for parts of your own. `automationdirect`
has parts that you can buy. A layout names one of those by its part number: `part="GMCB-3D-1"`.
"""

from .._parts import InDoor, OnRail, ScrewedDown
from .automationdirect import PARTS as _PARTS

PARTS: dict[str, OnRail | ScrewedDown | InDoor] = {p.part: p for p in _PARTS}
END_BRACKET = "KN-EB3"
