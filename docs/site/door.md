# The door

Lay out the panel first. Then place the devices in the door, each by the center of its cutout:

```python
from dinrail import *
from dinrail.hardware.generic import Lock

LATCH = Lock(width=1.2, height=1.2, depth=1, body=(1.2, 3))

with BackPanel(width=17, height=21) as panel:
    duct("1.5x3")
    with dinrail():
        device("CB1", part="GMCB-3D-1")
        device("PS1", part="PSR-24-120-3")
    duct("1.5x3")
    with dinrail():
        device("PLC1", part="C0-10DD2E-D")
    duct("1.5x3")

with Door(width=20, height=24, panel=panel, depth=8, title="Pump panel, door") as door:
    device("LOCK1", part=LATCH, at=(18, 4))
    device("LOCK2", part=LATCH, at=(18, 20))
    device("HMI1", part="CM5-T4W", at=(10, 5))
    device("TC1", part="SL4848-RR-D", at=(4.75, 16), label="Tank")
    device("PB1", part="GCX3202-24L", at=(8, 16), label="Start")
    device("PB2", part="GCX3131", at=(11, 16), label="Stop")

door.save("door.svg")
door.save_lists("door")
```

[![The door from the outside, with its cutouts and what is behind it](images/door.svg)](images/door.svg)

`at` is from the left and from the top of the door. `depth` is the room from the back panel to the closed door. The panel is behind the middle of the door, in light gray.

A `Lock` with no `cutout` comes with the enclosure: nothing else can be on it, and it isn't in the lists of holes and parts. `body` is the space that its latch turns in behind the door. For a lock that you add, give the `cutout`.

## Send it to be cut

`door.save("door.dxf")` writes it in full size, with the holes alone on the layer `CUTOUTS`. It needs `pip install "dinrail[dxf]"`.

## When something hits

Change it to `depth=6`, for a shallow enclosure:

```text
error: TC1 hits PLC1 when the door closes. It needs 0.63 in more.
```

[![The same door with a red banner, and the controller marked](images/door-too-shallow.svg)](images/door-too-shallow.svg)

Move the controller, or take a deeper enclosure. Plugs and wires need room too, and that isn't in the depth of a part.

## A device of your own

```python
from dinrail.hardware.generic import PilotLight

RUN = PilotLight("MY-LIGHT", width=1.2, height=1.2, cutout=0.89, depth=2.1)
```

`cutout` is a diameter, or a width and a height. `depth` is from the outside of the door to the back of the part. If its body is larger than its front, give that too, as in `body=(1.2, 1.6)`.
