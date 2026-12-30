# dinrail

Control panel layouts as code, the companion to [ferrule](https://github.com/ssweber/ferrule).

Write the panel the way it is built: rails, wire duct and the devices between them. dinrail will work out the positions and draw the layout to scale, as SVG and as a CAD drawing.

## Your own parts

A layout names the parts that dinrail knows by their part number. For any other part, take a type and give its size:

```python
from dinrail import *
from dinrail.hardware.generic import Relay, Transformer

K = Relay("MY-RELAY", width=1.1, height=3.1, center=1.4)
T = Transformer("MY-TRANSFORMER", units="mm", width=80, height=110)

with BackPanel(width=20, height=20) as panel:
    duct("1.5x3")
    with row():
        with dinrail():
            device("K1", part=K)
            device("K2", part=K)
        device("T1", part=T)
    duct("1.5x3")

panel.save("panel.svg")
```

`center` is from the top of the part down to the middle of the rail. Sizes are in inches, or in mm with `units="mm"`. The type also picks how the part looks on the drawing: `Breaker(poles=3, ...)` has three poles, and `look=""` makes any part a plain box. A part can also have its maker's gaps, its holes and more: see [`generic.py`](src/dinrail/hardware/generic.py). Keep your parts in a Python file of your own and import them, as [`automationdirect.py`](src/dinrail/hardware/automationdirect.py) does.

## Status

Early. The layout, its dimensioned SVG and the cut list work, and [`examples/tumbler.py`](examples/tumbler.py) shows how to write one. The link to ferrule, the door, and PDF and DXF come next. See [the plan](docs/prd.md).
