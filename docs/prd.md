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
- **A part with no published gap uses the shop's default**: 2 in to duct, or 1.5 in for a terminal block, and none to its neighbors on the rail, so they butt together. The drawing's notes list these parts.
- **A gap above or below a part counts up to the duct**, not only up to the next solid device. This is the safe reading of a maker's "free space", and it takes the most room.
- **The end of a rail needs no gap to the duct beside it**, except where the maker asks for one.
- **The recommendations are a target, and the panel decides.** Few real panels have room for all of them. On a panel that is too small, the largest gaps to a duct give way first, until everything fits: none is larger than one common limit, which is as large as the panel allows. They stop at 1 in, or 25 mm. Only the direction that is too small shrinks.
- **A gap that is smaller than its maker recommends is listed, and isn't a warning.** That holds for a panel that is too small and for a stated spacing. A pinned rail that takes space away is a warning, because nobody asked for that.

### Three kinds of space

| Kind | Whose | Example |
| --- | --- | --- |
| `Needs` | the part's. Without it, a plug doesn't fit or a door doesn't open | the ZL-RTB20's cable and wires: 0.5 in, printed as "Required" |
| `Gaps` | the maker's recommendation | CLICK: 3 in to duct |
| `Spacing` | the shop's preference | 2 in to duct, 1.5 in for terminal blocks |

- `Subpanel(..., spacing="tight")` chooses the spacing, and `dinrail(spacing=...)` changes it for one rail.
- `"normal"` follows the makers, and has 2 in to duct and 1.5 in for terminal blocks where they say nothing.
- `"tight"` is 1 in to duct for everything. It goes under the makers' recommendations above, below and next to a duct. It keeps their gaps between neighbors on a rail, so a PLC stays away from heat. It is also as far as gaps shrink to fit a panel.
- `Spacing(duct=1.5, terminals=1)` is a shop's own. It follows the makers unless it has `makers=False`.
- **What a part needs is kept in every spacing.** Only a pinned rail can take it away, and that is an error.
- Each part states its needs `above`, `below`, `left` and `right`. These are sides of the part, not of the panel, so they turn with it on a vertical rail.
- Some makers show that something needs space, and give no number. The battery door on top of a CLICK is scaled from the picture in its manual, by the 23 mm battery in it: 32 mm. With room for fingers, the CLICK needs 1.5 in. If a number can't be had, the part says so, and a note asks you to check it by hand.

## Numbers that a tape measure can find

The shop marks a panel with a tape, so 8 1/4 in is better than 8.15. The reference sheets do the same: 12.25, 28.88 and 11.88 in are all eighths.

- **Rails and ducts sit on a grid**, of 1/8 in or 1 mm. The room of each item is rounded up to it, so a gap can grow a little, and never shrinks. `Subpanel(grid=...)` changes it, and 0 turns it off. A rail with `at=` stays where you put it.
- **A rail or a duct between two things is cut short**, by 1/8 in or 3 mm, so that it drops in. `cut_short=` changes it. With one end open, it isn't cut short, because it can slide up against the other end. Every length is rounded down to the grid, and a rail with a `length` has exactly that length.
- The drawing prints fractions of an inch, and the lists print decimals for a spreadsheet.
- We know no shop's habit for mm. The 1 mm and 3 mm are a first guess.

## Depth: what the door brings with it

In a small box, a deep device in the door, such as a PID controller, can hit what is mounted behind it. The front view doesn't show this, so dinrail works it out:

- The user states the room between the panel and the closed door: `Door(panel=panel, depth=8)`. Makers don't print it, so measure it.
- A device in the door reaches back by its depth from the outside of the door. Its plugs and wires need room too, which is only checked where the maker states it. What stands behind it reaches forward by the rail's height plus its own depth.
- Where the two overlap in the front view, what is left between them is the gap. dinrail compares it with the gaps that the makers recommend, such as the 2 in between a CLICK PLC and a device in the door.
- The door's layout is seen from outside, as the panel's is, so both views line up when the door is closed.

The parts list gives each device's depth, and the finding names both devices and the gap. This needs numbers, not a 3D model.

## What a layout file looks like

This is a sketch of the first example.

```python
from dinrail import *

with Subpanel(width=28, height=27) as panel:
    with row(grow=1):
        duct("1.5x3")
        with column(grow=1):
            duct("1.5x3")
            with row():
                with dinrail():
                    device("TB1", part="KN-T12GRY", count=6)
                    bracket()
                    device("CB1", part="GMCB-3D-1")
                    device("PWS1", part="PSR-24-120-3")
                    device("PLC1", part="C0-10DD2E-D")
                    device("AI2", part="C0-04THM")
                device("T1", part="PH50MLI")        # not on a rail: screwed to the panel
            duct("1.5x3")
            with dinrail("35x7.5", grow=1):
                device("R5-8", part="RS4N-DE")
                device("C1", part="SC-E04P-24VAC")
            duct("1.5x3")
        duct("1.5x3")
        with dinrail(vertical=True):                # field terminals
            device("TB2", part="KN-T12GRY", count=10)
        duct("1.5x3")

panel.save("panel.svg")
```

- `Subpanel` and `Door` are the outer blocks. They are capitalized, as `Sheet` is in ferrule. The blocks and calls inside them are lower case. `Subpanel` is the word on the drawings of AutomationDirect and most other makers. The name isn't `Panel`, because that is the HMI's screen in pycmore and a test bench in ferrule, and because the size is that of the subpanel, not of the enclosure. Up to 0.3.0, the name was `BackPanel`.
- A subpanel stacks its items from top to bottom. `row` and `column` nest as in pycmore.
- `duct` is one word for both directions. The block that it sits in decides: it runs across in a panel or a column, and down in a row. The nesting decides which duct runs the full length and which one butts against it. In most of the reference layouts, the vertical ducts run through and the horizontal ones butt between them, so the examples do the same.
- `dinrail(type, length=...)` is a rail. The type is its size in mm, because that is how rail is sold, and it is `"35x7.5"` unless you give one. The name isn't `rail`, because `Rail` is a supply line in ferrule.
- **A rail with no `length` fills the space that it has.** With one, it is cut to that length and starts at the left, or at the top when it is vertical. A length that is too short for its devices is a finding.
- `dinrail(vertical=True)` runs down, whatever block it is in. It holds the field terminals at the side of the panel, with a duct on each side of it: one for the field wires, one for the panel's own. Its parts make a quarter turn clockwise with it, so the first one is at the top.
- `at=` pins the centerline of a rail or a duct, measured from the top of the panel, or from the left when it runs down. A pinned rail stays where you put it, and each gap that gets too small is a warning. Two pinned items on top of each other are an error.
- A device outside a rail is screwed to the panel.
- You arrange the devices, and dinrail keeps your order. The examples follow the usual habits: line voltage at the top, the bus bar or terminals that feed the control breaker to its left, and field terminals at the bottom or down one side.
- `grow` shares the space that is left. On a rail, a `spacer()` does this, and it marks the room for later devices.
- A rail with `grow` puts its extra room half above and half below the devices. `grow` never sets the length of a rail.
- The panel has a fixed size. dinrail never moves a device to another rail and never picks a larger panel. When a layout doesn't fit even with the smallest gaps, the finding gives the size that it needs, the next common size that it fits, and the part that takes the most room.
- `save_sizes` draws the layout on its panel and on the next two common sizes, to help choose. It is for the designer, so it is a file of its own and not a part of the sheet. The sizes are the enclosures that AutomationDirect has the most of in stock.

## The sheet

The shop builds from a print, and nobody sees the terminal there. So the sheet itself says what the panel is and what is wrong with it.

- **The drawing is black on white, like the schematic of ferrule.** Color is only for what is wrong. The texts have three sizes. Only the names of the devices are larger, and a label in a narrow box can be smaller. Bold is for titles and for what is wrong. Every pen and text is a share of the size of the panel, so a large panel and a small one print alike. In a DXF, each layer has a color of its own, as CAD users expect. Seven of the nine layouts by others that we compared are black only, and two color only the dimensions and some tags.
- **A layout with findings is always drawn**, so that you can see the problem. A red banner says "DO NOT BUILD" when there is an error, and an orange one says "DESIGNER CHECK" when there is a warning. The findings are listed beside the drawing.
- **The tables are a drawing of their own too**, `panel.table` and `door.table`, for a sheet of ferrule: `show=[panel, panel.table]`. ferrule draws both at one scale, so their texts have one size.
- **The designer can turn the warnings off** where the drawing is shown: `show=[panel(warnings=False), panel.table(warnings=False)]` in ferrule, or `save(..., warnings=False)`. A door has the same. Then the sheet has no orange, and no table of small gaps, and neither ferrule nor dinrail prints a warning about the panel. An error can't be turned off. There is no such setting for a whole project, because it would hide the warnings of the next panel too. `layout().findings` and `dinrail check` always have them all.
- **A layout that doesn't fit has no dimensions and no cut list.** What is past the edge of the panel is red.
- **Too little space beside a pinned rail is drawn where it is**, with both numbers: "1.12 of 3.15". It is orange for a warning, and red for an error. Gaps that are small by choice, or to fit the panel, are in a table.
- **A number stands on the side from which nothing hides what it is for.** With two columns of rails, the left column has its numbers at the left of the panel, and the right column at the right. A column in the middle has them at the start of its own rails and ducts. Ducts in rows work the same way, with the top and the bottom. A thin line runs from each number to its piece.
- **What the drawing can show isn't a note.** The corner that every number starts from and the margin are marked on the panel. The cut list says what opening a piece fits in. The space that a part needs, such as for a battery door, is drawn with its reason. The notes are only what someone has to do, and your own lines from `notes=`.
- Each rail and duct is drawn at the length that it is cut to, in the middle of its opening.
- **Every size in inches is a fraction, to 1/16**, as on a tape measure. A warning has decimals, because it compares two numbers.
- The length of a rail is drawn along the rail. The gaps between its devices go from device to device, and their arrows are clear of the end brackets. Devices with no number between them touch, or have just a bracket between them.
- A part that is screwed to the panel has a number for its left edge and one for its top edge. The table has its first hole from the corner, and the others from that one in the maker's own mm, because two rounded numbers don't give the space between two holes. The size is that of the hole in the part, not of the drill. `save_lists` writes every hole exactly.
- `device("MC1", label="Motion controller")` draws what a device is for with its tag.
- **The name of a device stays in its own box, and lies flat if it can.** Its letters are plain and narrow, 82% of their usual width, because the boxes are narrow and heavy letters stand out more than the lines. The flat names of a rail have one size and start at one height. That size is the largest one that suits each name with room for the usual size, and at most 1.8 times the usual one. A name without that room is turned, as large as its box allows, or stays flat and smaller if turning doesn't make it larger or leaves no room for its label. A part that is too slim for that has its name above it. Only such a name has a line, down to its part.
- **The numbers above and below the panel lie flat.** If they are so crowded that one would be far from its line, that side has them turned.
- **A text hides the lines behind it with a plain rectangle**, not with a white edge around each letter, which leaves the lines ragged. The rectangle stays inside the outline of the device. Every text, every mark for a hole and every cutout is in front of all the rectangles, because the shop drills and cuts from those.
- The column at the right has the title block, the parts, the cut list, the holes and the notes. `title=`, `drawing=`, `revision=` and `date=` print what you write, and dinrail never adds today's date, so the same file always gives the same drawing.
- The text grows with the panel, because the sheet is printed to fit the paper. A bar of 10 in or 200 mm gives the scale of a print.
- **The drawing has few words**, so that the text can be larger. A number whose line runs to a duct or a rail doesn't say so, and a duct says only "1.5x3 x 16 1/2". What has no room at a size that people can read goes to the notes.

## End brackets, end covers and room for a screwdriver

- Devices slide on a rail. CLICK modules lock together, and still slide left and right as one. So dinrail adds an end bracket wherever there is space to slide into: at both ends of a rail, on both sides of a spacer, and in a gap that a maker asks for.
- Between devices that touch, terminals too, brackets are yours to place: `bracket()` holds a device such as a relay, or is a small space between two of them. dinrail doesn't double it. `brackets=False` leaves out those that dinrail adds, on the whole panel or on one rail: `dinrail(brackets=False)`.
- `brackets="DN-EB35"` uses another end bracket in place of the KN-EB3, on the whole panel or on one rail.
- Modules that lock onto each other, such as a P1-RX and its cards, have no gap and no bracket between them, whatever their maker asks for beside other parts.
- A bracket counts as part of the gap that a maker asks for beside a part. The 5 mm beside a power supply is one bracket of 8 mm, and 25 mm to a hot part has one at each end. The devices on both sides of a bracket are still neighbors, so it never hides a hot one.
- Terminals that are open on one side get one end cover for each group. Its 1.3 mm counts.
- A part that is screwed to the panel keeps 1/2 in to the duct beside it, or 12 mm. `Spacing(beside=...)` changes it.

## The subpanel: margin and bolts

What counts is the usable space. A subpanel is smaller than its enclosure, and bolts hold it at the corners. The [NP2424](https://cdn.automationdirect.com/static/drawings/2d/NP2424.pdf) for a 24 x 24 in enclosure is 21 x 21 in. Each of its four 0.56 in holes is centered 0.88 in from both edges.

- **Margin.** Nothing goes within 1 in of the edge, or 25 mm on a panel in mm. `margin=` changes it. The NP2424 has 19 x 19 in of usable space.
- **Bolts.** The margin doesn't quite clear them: those holes reach 1.16 in from the edge. When dinrail knows where the bolts are, it keeps 0.5 in free around the center of each one, for the nut. A duct that would cover a bolt near its end stops short of it, and the cut list has the shorter length. A rail or a device that covers a bolt is a finding.
- `Subpanel("NP2424")` takes the size and the bolts from the part data. `Subpanel(width=21, height=21)` has the margin, and no known bolts, so the sheet asks the shop to mark them first. With `bolts=0.88`, dinrail knows them there too.

The margin and the 0.5 in are the shop's defaults, to be tuned with use. A small survey supports them: the real Tumbler box and the Precision Digital panel stop their duct short of the corners. The AMC panel runs its duct into them, and doesn't show its bolts.

## In scope

1. **Subpanel**: rails, wire duct and devices, with their tags.
2. **Dimensions**: the centerlines of rails and ducts, cut lengths, the gaps between devices, and the holes of the parts that are screwed to the panel. Centerlines and holes are measured from the top left corner of the panel.
3. **Cut list**: rail and duct by type and length, the parts, and the holes, as CSV files. `panel.save_lists("tumbler")` writes them.
4. **Door layout**: pushbuttons, lamps and the HMI, with their cutouts. The user gives each one its place, `at=(x, y)`: the center of its cutout, from the top left corner of the door. `door.save_lists("door")` writes the cutouts and the parts.
5. **Command**: `dinrail build pump.py` writes the drawings and the lists of each panel and door in the file, and `dinrail check pump.py` only prints the findings.
6. **Files**: SVG, PDF and DXF, by the end of the name in `panel.save()`. The PDF is one page of 11 x 17 in, or A3. The DXF is full size, in the unit of the panel, with a layer for each kind of thing.

## Findings

A mistake becomes a finding with `file:line` and a fix, as in ferrule. The drawing is still made, with the problem marked on it. The first version reports:

- a rail, row or column that does not fit, by how much, and the size that it needs
- a part with no size
- a gap that is smaller than a maker recommends
- a rail or a device that covers one of the panel's bolts
- a part that uses the shop's default gap (a note)
- a device in the door that hits what is behind it, or comes closer than a maker recommends
- a tag that is placed twice

## Part data

- Sizes and gaps come from the maker's drawing or instructions, with the source cited beside them. Never type one from memory. A size measured by hand says so.
- The rail's position is the hard one to find. AutomationDirect has a 2D drawing for most part numbers, at `https://cdn.automationdirect.com/static/drawings/2d/<part>.pdf`. The position comes from one of these, best first, and the part says which:
  1. **Printed.** PSR-24-120-3: 63.5 mm from the top, of 124. Its instruction sheet leaves this out.
  2. **Worked out from printed numbers.** SC-E04P-24VAC: 44.5 mm from the top, of 80. The drawing's centerline is halfway between terminals 49 mm apart, the top edge is 20 mm above the upper ones, and the height is 80 mm.
  3. **Scaled from the drawing**, when it shows the rail or its slot with no dimension: GMCB-3D-1, C0-10DD2E-D, C0-04THM, KN-T12GRY, KN-EB3, KPR-SCE-24VACDC-1, RS4N-DE and ZL-RTB20. First check the scale against two printed dimensions. The same address with `.zip` holds a DWG of the drawing, which is better to scale from than the PDF.
  4. **Measured on the part.**
- A centerline on a drawing isn't always the rail's. On the C2-03CPU it is halfway between the screw holes, 1.8 mm above the rail.
- `center` is from the top of a part down to the middle of the rail, and `height` is the whole part. That is how people measure one. A part without a `center` is drawn with the rail halfway up, and a warning on the sheet names it. The parts that dinrail ships always have one.
- Duct is only a width and a height, such as `duct("1.5x3")`, in the panel's unit. It needs no part data.
- Check the part number on the drawing itself. The file for T1E-1530G duct holds the drawing of T1E-1015.
- A part also says whether it gives off heat, because its neighbors' gaps depend on that. Transformers, drives, contactors and overloads do. A DC power supply doesn't: the CLICK manual asks for 3 in to "any heat producing device", and on the same page has the C0-00AC and C0-01AC supplies clip onto the PLC.
- `dinrail.hardware.generic` has the types: a relay, a contactor, a terminal block, a transformer and so on. A type says how its parts behave, such as giving off heat, and never a size, because a typical size would be built from. Only `width` and `height` are required.
- A type also has a look: a few light lines that stretch to the size, so that a breaker isn't a plain box. `poles=` and `ports=` change it, `look=` picks another, and `look=""` is a plain box. A look isn't the real part, so it shows no screws, and nothing is dimensioned to it.
- `dinrail.hardware.automationdirect` has the parts that the examples use, and a layout names them by part number. It is an example of a file that a shop writes for itself, and uses only the public names.
- A part gives its sizes in its own unit, inches or `units="mm"`, so that one file of parts works for every panel.
- A part may have no part number yet, to lay out a panel before its parts are chosen.
- The sizes live in dinrail, keyed by part number. ferrule needs no change.

## Constraints

- The core has no runtime dependencies. DXF export is an extra, `dinrail[dxf]`, built on ezdxf. A DXF that is simple enough to write by hand has no field for its unit, so an inch panel could open in mm.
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
4. The sheet: findings, gaps, title block and lists on the drawing.
5. A second panel: the AMC demo, against the dimensions that its drawing prints.

That is version 0.1. After it: more parts, the door with its depth check, PDF and DXF, a `dinrail build` command, and the user docs.

## A layout and its schematic

A device that is in the schematic and not on the panel is an expensive mistake, and so is a part number that differs between the two. ferrule is the one to check for both, because it knows the schematic.

- dinrail gives the list: `panel.devices` and `door.devices`. Each device has its `tag`, `part_number`, `count` and `site`. `str(site)` is `file:line` in the layout file.
- The end brackets are left out, unless they have a tag. A lock that comes with the enclosure is in the list of the door, and its `part.with_door` is true.

## Later: hold a panel that is built

Once a panel is built, its rails and ducts are screwed down. Devices still slide along a rail.

- A device added in the free space of a rail moves nothing else. This is the usual edit, so the first version has no lock.
- A device that reaches further, or asks for a larger gap, than the others on its rail moves that rail, and what is below it. `at=` holds the centerline of a rail, and turns the lost gaps into warnings. Nothing holds a duct yet.
- If this comes up in practice, a lock file could record where the rails and ducts are, as ferrule's does for wire numbers. An edit that needs one of them to move would then be a finding.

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

## Decided

1. **Units.** A part is always in mm, as makers print it. `Subpanel(..., units="in")` sets the unit of every other number in the file, the drawing and the lists.
2. **Where dimensions start.** At the top left corner of the panel, to the centerline of each rail and duct.
3. **Holes.** Parts that are screwed to the panel get their holes. A rail or a duct has its centerline and its length, and no screw positions at first.
