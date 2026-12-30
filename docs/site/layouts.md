# Layouts

A back panel stacks its items from top to bottom. `row()` puts them side by side, and `column()` stacks them again inside a row:

```python
from dinrail import *

with BackPanel(width=24, height=24, title="Rows and columns") as panel:
    with row(grow=1):
        duct("1.5x3")
        with column(grow=1):
            duct("1.5x3")
            with row():
                with dinrail():
                    device("CB1", part="GMCB-3D-1")
                    device("C1", part="SC-E04P-24VAC")
                device("T1", part="PH50MLI")
            duct("1.5x3")
            with dinrail(grow=1):
                device("PLC1", part="C0-10DD2E-D")
                device("AI2", part="C0-04THM")
            duct("1.5x3")
        duct("1.5x3")
        with dinrail(vertical=True):
            device("TB1", part="KN-T12GRY", count=20, label="Field")
        duct("1.5x3")

panel.save("rows.svg")
```

[![Three vertical ducts, with two rails and a transformer between the first two and field terminals between the others](images/rows.svg)](images/rows.svg)

A duct runs down in a row, and across everywhere else. A device outside a rail, like T1, is screwed to the panel. `grow=1` takes the space that is left.

## On a rail

| You write | You get |
| --- | --- |
| `dinrail(length=10)` | a rail of 10 in. Without a length, it fills its space. |
| `dinrail(vertical=True)` | a rail that runs down |
| `dinrail(at=7)` | its center at 7 in from the top, or from the left if it runs down |
| `spacer()` | all the free space |
| `spacer(1)` | 1 in |
| `bracket()` | an end bracket between two devices |

dinrail adds the end brackets where there is space: at the ends of a rail and beside a spacer. `brackets=False` turns that off.

## Spacing

`spacing=` goes on `BackPanel`, or on one `dinrail`:

| Spacing | From a device to the duct |
| --- | --- |
| `"normal"` | what the maker recommends, or 2 in. Terminals get 1.5 in. |
| `"tight"` | 1 in |
| `Spacing(duct=1.5, terminals=1)` | what the maker recommends, or your numbers |

On a panel that is too small for that, the gaps shrink to fit, down to 1 in.

## Millimeters

`BackPanel(..., units="mm")` changes the whole layout to mm.
