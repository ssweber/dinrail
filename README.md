# dinrail

Lay out a control panel in Python, and get a drawing to scale with the cut list. The companion to [ferrule](https://github.com/ssweber/ferrule), which draws the schematic.

```python
from dinrail import *

with Subpanel(width=16, height=15, title="First panel") as panel:
    duct("1.5x3")
    with dinrail():
        device("CB1", part="GMCB-3D-1")
        device("PLC1", part="C0-10DD2E-D")
        spacer()
        device("TB1", part="KN-T12GRY", count=12)
    duct("1.5x3")

panel.save("panel.svg")
```

![A breaker, a CLICK PLC and twelve terminals on one rail, between two ducts](https://raw.githubusercontent.com/ssweber/dinrail/main/docs/site/images/first.svg)

**[Read the docs](https://pyrung.com/dinrail/)**: a quickstart, layouts, and how to add your own parts.

Beta: it draws the subpanel and [the door](https://pyrung.com/dinrail/door/) as SVG, PDF and DXF, and writes the lists as CSV. Check a drawing before you cut metal from it. The next release of [ferrule](https://pyrung.com/ferrule/) can show it on a sheet of the schematic. See [the plan](docs/prd.md).
