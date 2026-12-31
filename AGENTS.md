# dinrail

Control panel layouts as code. ferrule draws the schematic, and dinrail draws the panel itself: the rails, the wire duct and the devices, to scale.

**Status:** beta. The panel, the door, the lists and all three formats work. `docs/prd.md` has the order of work.

## The plan

`docs/prd.md` is the plan for the first version. Read it before you write code. The main points:

- Every position hangs from the rail's centerline. A part states how far it reaches above and below the line where it clips in.
- `Subpanel` and `Door` are capitalized. The blocks and calls inside them are lower case.
- Gaps follow each maker's recommendation by default. A tighter gap is allowed, with a warning.
- The panel has a fixed size. What doesn't fit is a finding.
- The output is SVG, PDF or DXF, all from one scene.
- dinrail works without ferrule. The link to it is optional.

## Prior art to read first

- `../pycmore/src/pycmore/ea9/_layout.py`: rows, columns, `grow`, `gap` and `padding`. Its docstring has the rules. Read it on `origin/main`.
- `../ferrule/docs/decisions.md`: the layout of a panel is out of scope for ferrule. It belongs here.

## The code

A layout goes through these steps, and each one only reads what the steps before it made:

1. `_tree.py` collects the `with` blocks. A value with no meaning raises `LayoutError` here, and nothing after this step raises.
2. `_arrange.py` works out the positions, with the gap rules of `_gaps.py`. It judges nothing.
3. `_check.py` returns the findings. Each one names the items and the clearances that it is about. A layout with errors is still drawn, so that the user can see them.
4. `_draw.py` turns the layout into the plain shapes of `_scene.py`, and `_svg.py`, `_pdf.py` or `_dxf.py` writes them. A new format is a new writer. `_looks.py` has the light lines that show what kind of part a box is. `_names.py` puts the name of each device in its box. `_lists.py` makes the CSV files. `_picture.py` hands a drawing to another tool, such as ferrule, which relies on its fields.

A door goes the same way: `_door.py` has its places, the room behind each device and the findings, and `_draw_door.py` draws it. `_paper.py` has what both sheets share.

`_cli.py` is the `dinrail` command. It runs a layout file, and draws each panel and door that has a name in it.

## Rules

- Never type the dimensions of a part from memory. Enter them from the maker's drawing, and cite it.
- `hardware/generic.py` has the types of parts, with no maker and no size. `hardware/automationdirect.py` has parts that you can buy, and uses only the names that `generic` exports.
- Use American spelling.
- The repo is public. Reference drawings stay in the working tree, and `.gitignore` excludes `*.pdf`. Never force-add one.

## Commands

- **All (install, lint, test)**: `make`
- **Test**: `make test`
- **Lint**: `make lint` (`ruff check --fix`, `ruff format`, `ty check`). It edits files. CI runs `uv run python devtools/lint.py --check`.
- **Build**: `make build`
- **Docs site**: `make docs` draws the pictures from the code on the pages, and builds the site

## The docs site

The pages are in `docs/site`, and the site is https://pyrung.com/dinrail/. Keep them simple and straight to the point: one example that runs, its picture, and a line on how to read it. Leave out what the drawing or a message already tells the reader. Mention a trap only if they won't find it while they build.
