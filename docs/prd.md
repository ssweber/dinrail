# dinrail: PRD for the first version

## Goal

Lay out a control panel in Python that reads like the panel: duct, rails and devices, nested as they are built. dinrail works out every position and draws the panel to scale, with the dimensions and the cut list that the shop needs to build it.

ferrule draws the schematic. dinrail draws the metal.

## Users

- A panel builder who writes the schematic in ferrule and wants the layout from the same devices.
- Anyone who wants a layout to scale without CAD. dinrail works without ferrule.

## The idea: everything hangs from the rail's centerline

A device rarely clips on at its middle. A contactor with an overload under it reaches much further below the rail than above it. So a height alone can't say where the rail goes.

Each part therefore states its size from the line where it clips in:

| Fact | Meaning |
| --- | --- |
| `width` | along the rail |
| `above` | from the rail's centerline to the top edge |
| `below` | from the rail's centerline to the bottom edge |
| `depth` | from the front face of the rail to the front of the part |

The distance from a rail's centerline to the duct is what the shop measures, so these distances are the main dimensions on the drawing.

Depth starts at the rail because the rail's height varies. The RS4N-DE is 36 mm deep on a 7.5 mm rail and 43.5 mm on a 15 mm rail. dinrail adds the height of the rail.

The same rule covers the other cases:

- **A device with another mounted on it**, such as a contactor with its overload, is one body with one `above` and one `below`.
- **A device screwed to the panel** has a hole pattern in place of a clip line. Its depth starts at the panel.
- **A device in the door** is placed by the center of its cutout. Its bezel, and its body behind the door, are measured from there.

## Spacing: the maker's recommendation first

By default, dinrail spaces a layout as each maker recommends. The gap depends on what stands next to the device, and on which side. Two examples from Tumbler's parts:

| Part | Next to | Gap |
| --- | --- | --- |
| CLICK PLC | wire duct, or a device that gives off heat | 3 in |
| CLICK PLC | the enclosure, the door, or a device in the door | 2 in |
| PSR-24-120-3 | anything above it | 80 mm |
| PSR-24-120-3 | anything below it | 40 mm |
| PSR-24-120-3 | a device beside it | 5 mm, or 25 mm if that device gives off heat |

Sources: [CLICK hardware manual](https://cdn.automationdirect.com/static/manuals/c0userm/ch3.pdf), pages 3-15 and 3-16, and the [PSR-24-120-3 instructions](https://cdn.automationdirect.com/static/manuals/psxinstall/psr241203.pdf), page 1, for a unit mounted upright.

The rules:

- **A gap is the larger of what the two neighbors ask for**, not the sum.
- **Each device sets its own distance from the rail to the duct**: its `above` plus its gap to a duct. The largest one on the rail decides. A tall device with a small gap and a short one with a large gap can come out the same.
- **A part with no published gap uses the shop's default**: 2 in to duct, to be tuned with use, and none to its neighbors on the rail, so they butt together. You can set another value once for the whole layout. The drawing's notes list these parts.
- **You can go tighter, and dinrail says so.** Many real panels are built at the minimum size. A stated gap wins over the recommendation, and each recommendation that it misses becomes a warning with both numbers.

## Depth: what the door brings with it

In a small box, a deep device in the door, such as a PID controller, can hit what is mounted behind it. The front view doesn't show this, so dinrail works it out:

- The enclosure states the room between the panel and the closed door.
- A device in the door reaches back by its depth behind the door, plus the room for its plugs and wires. What stands behind it reaches forward by the rail's height plus its own depth.
- Where the two overlap in the front view, what is left between them is the gap. dinrail compares it with the gaps that the makers recommend, such as the 2 in between a CLICK PLC and a device in the door.
- The door's layout is seen from outside, as the panel's is, so both views line up when the door is closed.

The parts list gives each device's depth, and the finding names both devices and the gap. This needs numbers, not a 3D model.

## What a layout file looks like

This is a sketch. The sizes are examples.

```python
from dinrail import *

with Panel(width=21, height=27):
    with row(grow=1):
        duct("1.5x3")
        with column(grow=1):
            duct("1.5x3")
            with rail():
                device("CB1", part="GMCB-3D-1")
                device("PWS1", part="PSR-24-120-3")
                spacer()
            duct("1.5x3")
            with rail(grow=1):
                device("PLC1", part="C0-10DD2E-D")
                spacer()
                device("TB2", part="KN-T12GRY", count=10)
            duct("1.5x3")
        duct("1.5x3")
```

- `Panel` and `Door` are the outer blocks. They are capitalized, as `Sheet` is in ferrule and `Panel` is in pycmore. The blocks and calls inside them are lower case.
- A panel stacks its items from top to bottom. `row` and `column` nest as in pycmore.
- `duct` is one word for both directions. The block that it sits in decides: it runs across in a panel or a column, and down in a row. The nesting decides which duct runs the full length and which one butts against it.
- `rail` follows the same rule as `duct`: it runs across in a panel or a column, and down in a row. A rail that runs down holds the field terminals at the side of the panel, with a duct on each side of it: one for the field wires, one for the panel's own. Its parts make a quarter turn with it. A part that the maker wants upright gets a warning there.
- You arrange the devices, and dinrail keeps your order. The examples follow the usual habits: line voltage at the top, the bus bar or terminals that feed the control breaker to its left, and field terminals at the bottom or down one side.
- `grow` shares the space that is left. On a rail, a `spacer()` does this, and it marks the room for later devices.
- A `rail` with `grow` puts its extra height half above and half below the devices.
- The panel has a fixed size. dinrail never moves a device to another rail and never picks a larger panel. When a layout doesn't fit, the finding gives the size that it needs at the recommended spacing.

## In scope

1. **Back panel**: rails, wire duct and devices, with their tags.
2. **Dimensions**: rail centerlines, duct edges, cut lengths and hole positions.
3. **Cut list**: rail and duct by type and length, the parts, and the holes, as CSV files.
4. **Door layout**: pushbuttons, lamps and the HMI, with their cutouts.
5. **Files**: SVG, with export to PDF and DXF. The DXF is full size.
6. **Link to ferrule**, which is optional. `Panel(..., project="pump.py")` reads the devices of a ferrule project, and `device("CB1")` finds the part number by its tag.

## Findings

A mistake becomes a finding with `file:line` and a fix, as in ferrule. The drawing is still made, with the problem marked on it. The first version reports:

- a rail, row or column that does not fit, by how much, and the size that it needs
- a part with no size
- a gap that is smaller than a maker recommends
- a part that uses the shop's default gap (a note)
- a device in the door that hits what is behind it, or comes closer than a maker recommends
- a tag that is placed twice
- with ferrule: a device in the panel's location that is not on the layout, and a tag that the project does not have

## Part data

- Sizes and gaps come from the maker's drawing or instructions, with the source cited beside them. Never type one from memory. A size measured by hand says so.
- The rail's position is the hard one to find. AutomationDirect has a 2D drawing for most part numbers, at `https://cdn.automationdirect.com/static/drawings/2d/<part>.pdf`. The position comes from one of these, best first, and the part says which:
  1. **Printed.** PSR-24-120-3: 63.5 mm above and 60.5 mm below. Its instruction sheet leaves this out.
  2. **Worked out from printed numbers.** SC-E04P-24VAC: 44.5 mm above and 35.5 mm below. The drawing's centerline is halfway between terminals 49 mm apart, the top edge is 20 mm above the upper ones, and the height is 80 mm.
  3. **Scaled from the drawing**, when it shows the rail or its slot with no dimension: GMCB-3D-1, C0-10DD2E-D, C0-04THM, KN-T12GRY, KPR-SCE-24VACDC-1, RS4N-DE and ZL-RTB20. First check the scale against two printed dimensions. The same address with `.zip` holds a DWG of the drawing, which is better to scale from than the PDF.
  4. **Measured on the part.**
- A part without a rail position is a finding, never a guess at the middle.
- Duct is only a width and a height, such as `duct("1.5x3")`. It needs no part data.
- Check the part number on the drawing itself. The file for T1E-1530G duct holds the drawing of T1E-1015.
- A part also says whether it gives off heat, because its neighbors' gaps depend on that.
- dinrail ships the parts that its examples use. You can declare your own part in a layout file.
- The sizes live in dinrail, keyed by part number. ferrule needs no change.

## Constraints

- The core has no runtime dependencies. DXF export is an extra, `dinrail[dxf]`, built on ezdxf. The link is an extra too, `dinrail[ferrule]`.
- SVG, PDF and DXF come from one scene, so they show the same drawing.
- The same file always gives the same output.

## Out of scope

- Moving devices to make them fit, and choosing a panel or an enclosure
- Checks on the arrangement, such as line voltage at the top and terminals at the bottom. They can come later.
- Routing wires, and how full a duct gets
- Heat
- 3D. The shop builds from the 2D drawing, and the makers' models run from 0.5 to 31 MB each. A later version could export each part as a plain box, which needs no new part data.
- DWG files. CAD programs open the DXF.

## Answer key

The spacing rules above, worked out by hand. The first example takes the main panel's devices from ferrule's `examples/tumbler/tumbler.py`, because they are real parts with published data. Each centerline and edge in its test is calculated on paper from the cited numbers.

The real Tumbler box is not the target. It is built at the minimum size. It is still useful as a second example, for a tight layout: its warnings should name the gaps where the box is smaller than the makers recommend. That needs the box measured, and nothing else waits for it.

**Done:** the drawing matches the hand calculation, and a panel builder reads the dimensions without asking a question.

## Reference layouts

Published drawings say what is normal. They stay on our own disks, never in the repo.

| Drawing | What it shows |
| --- | --- |
| [AutomationDirect AMC demo panel](https://cdn.automationdirect.com/static/video-resources/VID-EN-0019%20Build%20Control%20Panel/VID-EN-0019_BOM_Schematics_Wiring_Etc.pdf), PDF page 9 | a full subpanel, in inches. The centerlines of rails and ducts are dimensioned from the top edge. 3 in between the motion controller and the duct. Terminals at the bottom. |
| [Precision Digital UL 508A panel](https://predig.com/files/PDEA-A5PVA6-PL-1FGYRH-H-R.pdf), sheet 6 | a small subpanel. The rail centerlines are dashed and dimensioned from the bottom edge. The duct lengths are dimensioned. 1 in between the breaker and the duct. |
| [LANL E-6055](https://engstandards.lanl.gov/drawings_details/IC_pdf/E-6055-r0_IC.pdf) | the panel and its door, side by side. The 480 V and 120 V terminal strips run down the right side, along a vertical duct. |
| [Hybrid PLC text, chapter 9](https://hybridplc.org/wp-content/uploads/chap9_S.pdf), pages 18 and 19 | a terminal strip down one side with a duct on both sides, one of them kept for field wires |
| [AutomationDirect design guide](https://support.automationdirect.com/docs/controlsystemdesign.pdf), pages 20 and 21 | higher voltages toward the top, away from the electronics |

The AMC panel is a second answer key: its layout, written in dinrail, should give the dimensions that the sheet prints. A photo of the real Tumbler box shows the opposite case, a panel packed at the minimum size.

## Order of work

1. Part data for the first example: sizes, rail positions and gaps, each with its source.
2. The layout and its SVG: the centerline, the gaps, `grow`, and the finding for what doesn't fit.
3. Dimensions and the cut list.
4. The link to ferrule.
5. The door.
6. PDF and DXF.

## Later: read a part from its STEP file

Point a tool at a maker's 3D model. It finds where a DIN rail fits, and proposes `width`, `above`, `below` and `depth`. AutomationDirect has models at `https://ftp.automationdirect.com/support/drawings/3d/step/<part>.STEP`, for all 13 of the Tumbler parts that we tried.

- **How:** cut the model into 40 slices. Near its back, look for two walls about 35 mm apart, with a lip behind each and a flat face for the rail to rest on.
- **The file's axes mean nothing.** Each designer picks their own, so the tool tries every direction.
- **It proposes, and you pick.** It shows its best matches as pictures, with the rail drawn in. You also say which end is up, because the model doesn't.
- **The outer box is not always the body.** Release clips and mounting tabs reach past it, so the tool reports both.
- **It is a separate tool for entering parts.** The core still has no runtime dependencies. Only this tool needs a STEP reader.

A trial on 2026-12-30 showed that this can work, and that it isn't ready:

- Reading a model takes 1 to 17 s, once. The search then takes 0.5 s or less.
- The first match was right for 6 of 12 rail-mounted parts. Four of these were checked by eye only. On the PSR-24-240-3, which wasn't used for tuning, it was within about 0.2 mm of the drawing.
- It got the PSR-24-120-3, PSRP-24-240, GMCB-3D-1, KPR-SCE-24VACDC-1 and ZL-RTB20 wrong or missed them. The right match for the SC-E04P-24VAC was third.
- It also proposes a rail for parts that have no clip, and a high score doesn't prove that a match is right.
- Next to try: let the user click the back of the part first, which should remove most of the wrong matches.

## Prior art: OpenECraft

[OpenECraft](https://github.com/nilres/OpenECraft) is an electrical CAE editor in Rust with a 3D panel layout, under the MIT and Apache 2.0 licenses. Its part data is close to ours: a rail offset from the middle of the device, a clip-on depth, and separate clearances above, below, left, right and in front. It draws a part as a plain box when it has no model. We found no code in it that detects the rail in a model.

## Open questions

Each has a suggested answer.

1. **Units.** Parts in mm, as makers print them, and the panel in inches or mm? *Suggested: a part is always in mm. `Panel(..., units="in")` sets the unit of every other number in the file and of the drawing.*
2. **Where dimensions start.** The AMC sheet measures down from the top edge, and Precision Digital up from the bottom. *Suggested: the top left corner of the panel, to the centerline of each rail and duct.*
3. **Holes in rail and duct.** Do you want each screw position, or only the centerline and the length? *Suggested: only the centerline and the length at first. Devices that are screwed to the panel get their holes.*
