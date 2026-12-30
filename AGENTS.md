# dinrail

Control panel layouts as code. ferrule draws the schematic, and dinrail draws the panel itself: the rails, the wire duct and the devices, to scale.

**Status:** planning. The package is empty.

## The plan

- A layout file is nested `with` blocks, in the style of bootstack's and pycmore's rows and columns: a panel holds rails and duct, and a rail holds devices.
- Wire duct runs across the panel (a duct row) or down it (a duct column).
- `grow` divides the space that is left, as it does in pycmore.
- The output is a drawing to scale, as SVG and as a CAD file (DWG or DXF, not decided).

The names of the blocks are not decided. pycmore capitalizes its outer blocks (`Panel`, `Screen`) and keeps `row` and `column` in lower case.

## Prior art to read first

- `../pycmore/src/pycmore/ea9/_layout.py`: rows, columns, `grow`, `gap` and `padding`. Its docstring has the rules. Read it on `origin/main`.
- `../ferrule/docs/decisions.md`: the layout of a panel is out of scope for ferrule. It belongs here.

## Rules

- Never type the dimensions of a part from memory. Enter them from the maker's drawing, and cite it.
- Use American spelling.
- The repo is public. Reference drawings stay in the working tree, and `.gitignore` excludes `*.pdf`. Never force-add one.

## Commands

- **All (install, lint, test)**: `make`
- **Test**: `make test`
- **Lint**: `make lint` (`ruff check --fix`, `ruff format`, `ty check`). It edits files. CI runs `uv run python devtools/lint.py --check`.
- **Build**: `make build`
