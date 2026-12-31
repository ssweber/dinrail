"""What a kind of part looks like: a few light lines, so that a breaker isn't a plain box.

A look stretches to the size of the part. It isn't the real part, so it has no screws to count, and
nothing is dimensioned to it. The middle stays free for the tag.

Each look draws one part that stands upright, `w` wide and `h` high, from its top left corner. `n` is
its poles or its ports.
"""

from __future__ import annotations

from collections.abc import Callable

from ._scene import Circle, Line, Rect, Shape

LINE, FRONT = "look", "look-front"
Look = Callable[[float, float, int], list[Shape]]


def _across(w: float, *heights: float) -> list[Shape]:
    return [Line(LINE, ((0, y), (w, y))) for y in heights]


def _poles(w: float, h: float, n: int) -> list[Shape]:
    return [Line(LINE, ((w * i / n, 0), (w * i / n, h))) for i in range(1, n)]


def _end(h: float) -> float:
    """How far the wires' end of a part reaches in."""
    return min(12.0, 0.16 * h)


def _vents(w: float, h: float) -> list[Shape]:
    lines = [h * (0.05 + 0.022 * i) for i in range(5)]
    return [Line(LINE, ((0.18 * w, y), (0.82 * w, y))) for y in lines]


def _lights(w: float, h: float) -> list[Shape]:
    """A strip of status lights at the top."""
    size = min(2.4, 0.05 * h, 0.2 * w)
    count = max(1, min(8, int(0.8 * w / (2.2 * size))))
    first = (w - (2 * count - 1) * size) / 2
    y = 0.065 * h - size / 2
    lights = [Rect(LINE, first + 2 * i * size, y, size, size) for i in range(count)]
    return [*lights, *_across(w, 0.13 * h)]


def _dial(w: float, h: float, y: float) -> list[Shape]:
    """The dial of an overload, and its reset button."""
    size = min(0.14 * w, 0.07 * h, 6.0)
    button = Rect(FRONT, 0.68 * w - size * 0.8, y - size * 0.8, 1.6 * size, 1.6 * size, radius=1)
    return [Circle(LINE, 0.32 * w, y, size), button]


def _breaker(w: float, h: float, n: int) -> list[Shape]:
    end = _end(h)
    handle = Rect(FRONT, 0.14 * w, 0.17 * h, 0.72 * w, min(8.0, 0.08 * h), radius=1)
    return [*_poles(w, h, n), *_across(w, end, h - end), handle]


def _fuse(w: float, h: float, n: int) -> list[Shape]:
    end, each = _end(h), w / n
    levers = [
        Rect(LINE, (i + 0.18) * each, end, 0.64 * each, h - 2 * end, radius=1.5) for i in range(n)
    ]
    return [*_poles(w, h, n), *levers]


def _power_supply(w: float, h: float, n: int) -> list[Shape]:
    return [*_vents(w, h), *_across(w, h - _end(h))]


def _plc(w: float, h: float, n: int) -> list[Shape]:
    return [*_lights(w, h), Rect(LINE, 0.12 * w, 0.78 * h, 0.76 * w, 0.16 * h)]


def _plc_card(w: float, h: float, n: int) -> list[Shape]:
    return [*_lights(w, h), Rect(LINE, 0.12 * w, 0.19 * h, 0.76 * w, 0.75 * h)]


def _relay(w: float, h: float, n: int) -> list[Shape]:
    """A plug-in relay between the two shoulders of its socket."""
    body = Rect(LINE, 0.11 * w, 0.225 * h, 0.78 * w, 0.55 * h, radius=min(1.5, 0.1 * w))
    return [*_across(w, 0.17 * h, 0.83 * h), body]


def _timer(w: float, h: float, n: int) -> list[Shape]:
    size = min(0.25 * w, 0.07 * h)
    y = 0.2 * h
    face = Rect(LINE, 0.1 * w, 0.1 * h, 0.8 * w, 0.8 * h, radius=min(1.5, 0.1 * w))
    hand = Line(LINE, ((w / 2, y), (w / 2 + 0.7 * size, y - 0.7 * size)))
    return [face, Circle(LINE, w / 2, y, size), hand]


def _front(w: float, h: float, drop: float) -> list[Shape]:
    """The front of a contactor, which steps down around the block that moves."""
    top, low = _end(h), _end(h) + drop * h
    left, right = 0.275 * w, 0.725 * w
    step = ((0, top), (left, top), (left, low), (right, low), (right, top), (w, top))
    size = min(0.26 * w, 0.65 * drop * h)
    middle = Rect(FRONT, (w - size) / 2, (top + low - size) / 2, size, size, radius=size / 10)
    return [Line(LINE, step), middle]


def _contactor(w: float, h: float, n: int) -> list[Shape]:
    return [*_front(w, h, 0.17), *_across(w, h - _end(h))]


def _overload(w: float, h: float, n: int) -> list[Shape]:
    return [*_dial(w, h, 0.17 * h), *_across(w, h - _end(h))]


def _starter(w: float, h: float, n: int) -> list[Shape]:
    return [*_front(w, h, 0.13), *_across(w, 0.74 * h, h - _end(h)), *_dial(w, h, 0.82 * h)]


def _terminal(w: float, h: float, n: int) -> list[Shape]:
    return _across(w, 0.2 * h, 0.8 * h)


def _power_block(w: float, h: float, n: int) -> list[Shape]:
    each, high = w / n, 0.2 * h
    blocks = [
        Rect(FRONT, (i + 0.15) * each, y, 0.7 * each, high)
        for i in range(n)
        for y in (0.07 * h, 0.93 * h - high)
    ]
    return [*_poles(w, h, n), *blocks]


def _ethernet_switch(w: float, h: float, n: int) -> list[Shape]:
    """All the ports are near the top, because a tag that hides one would give a wrong count."""
    columns = 1 if n <= 6 else 2
    rows = -(-n // columns)
    step = min(0.23 * h / rows, 0.8 * w / columns)
    size, left = 0.75 * step, (w - (columns - 0.25) * step) / 2
    spots = [(left + i % columns * step, 0.05 * h + i // columns * step) for i in range(n)]
    return [Rect(LINE, x, y, size, size) for x, y in spots]


def _transformer(w: float, h: float, n: int) -> list[Shape]:
    core = Rect(LINE, 0.14 * w, 0.12 * h, 0.72 * w, 0.76 * h)

    def winding(y: float) -> Shape:
        bow = [(i / 4 - 1, y + 0.03 * h * (1 - (i / 4 - 1) ** 2)) for i in range(9)]
        return Line(LINE, tuple((w * (0.5 + 0.28 * x), y) for x, y in bow))

    windings = [winding(y * h) for y in (0.2, 0.235, 0.74, 0.775)]
    return [*_across(w, 0.12 * h, 0.88 * h), core, *windings]


def _drive(w: float, h: float, n: int) -> list[Shape]:
    keypad = Rect(LINE, 0.2 * w, 0.18 * h, 0.6 * w, 0.18 * h, radius=2)
    screen = Rect(FRONT, 0.28 * w, 0.205 * h, 0.44 * w, 0.055 * h)
    return [*_vents(w, h), keypad, screen, *_across(w, 0.86 * h)]


def _motor_protector(w: float, h: float, n: int) -> list[Shape]:
    """A breaker with a knob in place of the handle."""
    end, y = _end(h), 0.27 * h
    size = min(0.3 * w, 0.09 * h)
    grip = Rect(FRONT, w / 2 - 0.8 * size, y - 0.25 * size, 1.6 * size, 0.5 * size, radius=size / 8)
    return [*_across(w, end, h - end), Circle(LINE, w / 2, y, size), grip]


def _disconnect(w: float, h: float, n: int) -> list[Shape]:
    end = _end(h)
    plate = Rect(LINE, 0.28 * w, end + 0.04 * h, 0.44 * w, 0.18 * h, radius=2)
    handle = Rect(FRONT, 0.42 * w, end + 0.06 * h, 0.16 * w, 0.14 * h, radius=1)
    return [*_across(w, end, h - end), plate, handle]


def _hmi(w: float, h: float, n: int) -> list[Shape]:
    edge = 0.1 * min(w, h)
    return [Rect(FRONT, edge, edge, w - 2 * edge, h - 2 * edge)]


def _controller(w: float, h: float, n: int) -> list[Shape]:
    """Two rows of digits above its keys."""
    key, y = 0.15 * w, 0.76 * h
    keys = [Rect(LINE, (0.11 + 0.21 * i) * w, y, key, 0.11 * h, radius=1) for i in range(4)]
    return [Rect(FRONT, 0.15 * w, 0.14 * h, 0.7 * w, 0.46 * h), *keys]


def _ring(w: float, h: float, size: float, style: str = LINE) -> Shape:
    return Circle(style, w / 2, h / 2, size * min(w, h) / 2)


def _pushbutton(w: float, h: float, n: int) -> list[Shape]:
    return [_ring(w, h, 0.8, FRONT)]


def _selector(w: float, h: float, n: int) -> list[Shape]:
    wide, high = 0.2 * min(w, h), 0.74 * min(w, h)
    return [_ring(w, h, 0.8), Rect(FRONT, (w - wide) / 2, (h - high) / 2, wide, high, radius=1)]


def _lock(w: float, h: float, n: int) -> list[Shape]:
    size = min(w, h)
    slot = Rect(FRONT, w / 2 - 0.06 * size, h / 2, 0.12 * size, 0.28 * size)
    return [_ring(w, h, 0.8), slot, Circle(FRONT, w / 2, h / 2 - 0.06 * size, 0.13 * size)]


def _pilot_light(w: float, h: float, n: int) -> list[Shape]:
    return [_ring(w, h, 0.8), _ring(w, h, 0.55)]


LOOKS: dict[str, Look] = {
    "breaker": _breaker,
    "contactor": _contactor,
    "controller": _controller,
    "disconnect": _disconnect,
    "drive": _drive,
    "ethernet switch": _ethernet_switch,
    "fuse": _fuse,
    "hmi": _hmi,
    "lock": _lock,
    "motor protector": _motor_protector,
    "overload": _overload,
    "pilot light": _pilot_light,
    "plc": _plc,
    "plc card": _plc_card,
    "power block": _power_block,
    "power supply": _power_supply,
    "pushbutton": _pushbutton,
    "relay": _relay,
    "selector": _selector,
    "starter": _starter,
    "terminal": _terminal,
    "timer": _timer,
    "transformer": _transformer,
}


def turned(shape: Shape, x: float, y: float, across: float) -> Shape:
    """A shape of a part that is turned a quarter clockwise, in a box at x, y that is `across` wide."""

    def spot(u: float, v: float) -> tuple[float, float]:
        return x + across - v, y + u

    match shape:
        case Rect():
            left, top = spot(shape.x, shape.y + shape.height)
            size = (shape.height, shape.width)
            return Rect(shape.style, left, top, *size, radius=shape.radius)
        case Line():
            return Line(shape.style, tuple(spot(*point) for point in shape.points))
        case Circle():
            return Circle(shape.style, *spot(shape.x, shape.y), shape.radius)
    return shape


def moved(shape: Shape, x: float, y: float) -> Shape:
    match shape:
        case Rect():
            size = (shape.width, shape.height)
            return Rect(shape.style, x + shape.x, y + shape.y, *size, radius=shape.radius)
        case Line():
            return Line(shape.style, tuple((x + u, y + v) for u, v in shape.points))
        case Circle():
            return Circle(shape.style, x + shape.x, y + shape.y, shape.radius)
    return shape
