# BOB profile: dinrail

Repo-specific rules for the `bob` plugin's skill. The plugin's own rules (merge on green, the
release is the user's, PR text) apply as written.

## Paths

- Base `main`. There is no merge queue. Each READY branch becomes its own pull request.
- Worktrees: `R worktree new <name> --branch <type>/<name>` (`feat/`, `fix/`, `chore/`,
  `refactor/`, `docs/`), which makes `../dinrail-wt/<name>` from `origin/main`.
- `<jobs>` is `../dinrail-wt/.bob/jobs`: one folder per job (`BRIEF.md`, `HANDOFF.md`,
  `REVIEW.md`, `PR.md`) and the arc's `LEDGER.md`.
- The GitHub issues are the plan of record.

## Correctness contract (put in every builder and reviewer brief)

- `AGENTS.md` is the contract. If the code needs one of its rules to change, the builder stops
  and says so in its hand-back.
- A bug fix comes with a regression test that fails on the base and passes on the branch.

## Gate

The local gate is `make lint && make test`, on the branch's last commit. Afterwards the worktree
must be clean, which means that lint rewrote nothing. Read the exit code directly, never through
a pipe without `pipefail`.

CI reruns lint and the tests on Linux for Python 3.11 to 3.14, summed up by the `ci` check, which
`main` requires.

## Releases

The release is the user's. Never tag or publish.

## Gotcha

Agent `isolation: worktree` may fail on Windows because paths differ in case (`documents` and
`Documents`). Always cut the worktree with `R worktree new`, and give the builder the path in its
brief.
