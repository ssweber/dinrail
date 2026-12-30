# dinrail

Control panel layouts as code. ferrule draws the schematic, and dinrail draws the panel itself: the rails, the wire duct and the devices, to scale.

**Status:** early. The layout and its SVG work. `docs/prd.md` has the order of work.

## The plan

`docs/prd.md` is the plan for the first version. Read it before you write code. The main points:

- Every position hangs from the rail's centerline. A part states how far it reaches above and below the line where it clips in.
- `BackPanel` and `Door` are capitalized. The blocks and calls inside them are lower case.
- Gaps follow each maker's recommendation by default. A tighter gap is allowed, with a warning.
- The panel has a fixed size. What doesn't fit is a finding.
- The output is SVG, with export to PDF and DXF.
- dinrail works without ferrule. The link to it is optional.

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
