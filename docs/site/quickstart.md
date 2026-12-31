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

with Subpanel(width=16, height=26, title="Pump panel") as panel:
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
panel.save_sizes("pump-sizes.svg")
```

The size is that of the subpanel, which is the plate inside, not of the enclosure. `spacer()` takes the free space on the rail, so the terminals go to the right end.

## Draw it

```bash
python pump.py
```

Open `pump.svg` in a browser:

[![The pump panel, with its dimensions, parts and cut list](images/pump.svg)](images/pump.svg)

Name it `pump.pdf` to print it on 11 x 17 in paper, or on A3 for a panel in mm. Name it `pump.dxf` for CAD, in full size. A DXF needs one more package:

```bash
pip install "dinrail[dxf]"
```

`save_lists` writes the cuts, the parts and the holes as CSV files.

`panel.save("pump.svg", tables=False)` leaves out the tables, to put the drawing in a manual or in another drawing set.

In [ferrule](https://pyrung.com/ferrule/), after 0.1.0, a sheet can show the panel and its lists beside the schematic: `Sheet("Panel layout", show=[panel, panel.table])`.

To leave out the warnings, write `show=[panel(warnings=False), panel.table(warnings=False)]`. For a file, write `panel.save("pump.svg", warnings=False)`. An error is always shown.

Or leave out the lines that save, and run this:

```bash
dinrail build pump.py
```

It writes the SVG, the PDF and the lists of each panel and door in the file. Add `--dxf` for the DXF, `--no-tables` for only the drawing, and `--out shop` to write them to a folder. `dinrail check pump.py` writes nothing, and only prints what is wrong.

## Choose the size

The gaps to the duct shrink to fit the panel that you give, down to 1 in. `save_sizes` draws your panel beside the next two common sizes. With `height=20`:

[![The pump panel at 20 in, and in enclosures of 24 x 20 and 30 x 24 in](images/pump-20-sizes.svg)](images/pump-20-sizes.svg)

The drawing lists each gap that is smaller than its maker recommends.

## When it doesn't fit

Change it to `height=18` and run it again:

```text
error: The layout doesn't fit. It needs a subpanel of at least 16.00 x 19.38 in, and this one
is 16.00 x 18.00 in. The tallest row takes 7.00 in, mostly for PS1. The next common size that it
fits is 17 x 21 in, in an enclosure 24 high and 20 wide.
```

[![The same panel, too small, with a red banner](images/pump-too-small.svg)](images/pump-too-small.svg)

Next: [Layouts](layouts.md) and [Parts](parts.md).
