# Quickstart

Lay out a small pump panel.

## Install

```bash
# Requires Python 3.11+
pip install dinrail
```

## Write the panel

Save this as `pump.py`:

```python
from dinrail import *

with BackPanel(width=16, height=26, title="Pump panel") as panel:
    duct("1.5x3")
    with dinrail():
        device("CB1", part="GMCB-3D-1", label="Main")
        device("PS1", part="PSR-24-120-3", label="24 VDC")
    duct("1.5x3")
    with dinrail():
        device("PLC1", part="C0-10DD2E-D")
        spacer()
        device("TB1", part="KN-T12GRY", count=12, label="Field")
    duct("1.5x3")

panel.save("pump.svg")
panel.save_lists("pump")
```

`BackPanel` takes the size of the back panel, not of the enclosure. `spacer()` takes the free space on the rail, so the terminals go to the right end.

## Draw it

```bash
python pump.py
```

Open `pump.svg` in a browser:

[![The pump panel, with its dimensions, parts and cut list](images/pump.svg)](images/pump.svg)

`save_lists` writes the cuts, the parts and the holes as CSV files.

## When it doesn't fit

Change `height=26` to `height=18` and run it again:

```text
error: The layout doesn't fit. It needs a back panel of 16.00 x 25.63 in, and this one is
16.00 x 18.00 in. The tallest row takes 9.75 in, mostly for PS1.
```

[![The same panel, too small, with a red banner](images/pump-too-small.svg)](images/pump-too-small.svg)

Take a larger panel, or add `spacing="tight"` to `BackPanel`. The drawing then lists each gap that is smaller than its maker recommends.

Next: [Layouts](layouts.md) and [Parts](parts.md).
