# dinrail

Lay out a control panel in Python, and get a drawing to scale with the cut list.

```python
from dinrail import *

with BackPanel(width=16, height=15, title="First panel") as panel:
    duct("1.5x3")
    with dinrail():
        device("CB1", part="GMCB-3D-1")
        device("PLC1", part="C0-10DD2E-D")
        spacer()
        device("TB1", part="KN-T12GRY", count=12)
    duct("1.5x3")

panel.save("first.svg")
```

[![A breaker, a CLICK PLC and twelve terminals on one rail, between two ducts](images/first.svg)](images/first.svg)

Read the code from top to bottom, like the panel: a duct, a rail with its devices from left to right, and another duct.

```bash
pip install dinrail
```

## How it works

**You write the order.** dinrail works out the positions, and never moves a device to another rail.

**The makers' gaps come first.** A CLICK PLC keeps 3 in to the duct, because its manual says so. You can go tighter, and the drawing lists what is under the recommendation.

**The drawing is for the shop.** It has the centers of the rails and ducts, the parts, the cut list and the holes, in fractions of an inch or in mm.

## Where to go

1. [Quickstart](quickstart.md): a small pump panel.
2. [Layouts](layouts.md): side ducts, vertical rails, brackets and spacing.
3. [Parts](parts.md): add your own, and see the ones that dinrail knows.

[ferrule](https://pyrung.com/ferrule/) draws the schematic for the same panel.
