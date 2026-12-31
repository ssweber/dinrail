# BOB profile: dinrail

Repo-specific rules for the `bob` plugin's skill. The plugin's own rules (merge on green, the
release is the user's, PR text) apply as written. This file adds dinrail's.

## Paths

- The main checkout is on branch `main`. There is no merge queue.
  Each READY branch becomes its own pull request.
- Worktrees: `R worktree new <name> --branch <type>/<name>` (`feat/`, `fix/`, `chore/`,
  `refactor/`, `docs/`), which makes `../dinrail-wt/<name>` from `origin/main`.
- `<jobs>` is `../dinrail-wt/.bob/jobs`: one folder per job (`BRIEF.md`, `HANDOFF.md`,
  `REVIEW.md`, `PR.md`) and the arc's `LEDGER.md`.
- `docs/prd.md` is the plan and holds the design. Later work goes into GitHub issues.

## Correctness contract (put in every builder and reviewer brief)

- `AGENTS.md` and `docs/prd.md` are the contract. If the code needs one of their rules to change,
  the builder stops and says so in its hand-back.
- A shop cuts and drills metal from these drawings. The worst fault is a wrong number, or a
  problem that has no finding. After it come a changed drawing for a layout that was right, an
  error on a good layout, and a crash.
- After `_tree.py`, nothing raises. A mistake in a layout becomes a finding with `file:line`, and
  the layout is still drawn.
- Never type the size of a part from memory. Enter it from the maker's drawing, and cite it.
- The expected numbers in a test are worked out by hand, with the sum in a comment. Never copy
  them from the output.
- A bug fix comes with a regression test that fails on the base and passes on the branch.
- The core has no runtime dependencies. `ezdxf` is only in the extra `dxf`, pinned to one version.
- The same layout gives the same bytes in every format: no date, no path, no random id.
- ferrule calls `picture()` on a panel, a door or the `table` of one. The fields of `Picture`,
  in `_picture.py`, are a promise to it. Add a field if you need one, but don't change what one
  means.

## Private material (put in every brief)

- The repo is public. Never commit a PDF, and never force-add one. `.gitignore` excludes
  `*.pdf`, `/reference/` and `scratchpad/`.
- Makers' drawings stay in Sam's working tree. Never send one, or a photo of a real box, to
  another service or another model.
- Nothing from a client's drawing goes into the repo, not even a word that names the process.

## Gate

- The local gate is `make lint && make test`, on the branch's last commit. Afterwards the worktree
  must be clean, which means that lint rewrote nothing. Read the exit code directly, never
  through a pipe without `pipefail`.
- A change to a drawing changes the pictures of the docs. Run
  `uv run python devtools/docs_pictures.py` and commit them. A test fails while they are old.
- When a change alters how a drawing looks, look at the drawing yourself, and send Sam a picture.
- CI reruns lint and the tests on Linux for Python 3.11 to 3.14, summed up by the `ci` check, which
  `main` requires. It also builds the docs site with `--strict`, which the local gate doesn't. Tests on this machine run on Python 3.13, which `.python-version` names.

## Docs

The pages are in `docs/site`. Keep them simple and straight to the point (Sam). Mention a trap only
if a reader won't find it while they build. Every Python code block on a page runs in the tests.

## Models

- Builders: Opus at `effort: high` by default. Sonnet for docs-only, tests-only or a single part.
- Reviewers: Opus at `effort: high` for any code branch. Sonnet for docs-only and tests-only.
- Read-only questions about the code or the docs: `bob:bob-investigator`, Sonnet.
- Use Fable only when Sam asks for it.

## Releases

The release is the user's. Never tag or publish.

There is no CHANGELOG yet, so the notes of the GitHub release are the record. Sam decides when to
start one.

## Ground truth

The makers' drawings and Sam. Ask Sam about shop practice (gaps, brackets, where the terminals go)
rather than guess. `docs/prd.md` has what is decided.

## Gotcha

Agent `isolation: worktree` may fail on Windows because paths differ in case (`documents` and
`Documents`). Always cut the worktree with `R worktree new`, and give the builder the path in its
brief.
