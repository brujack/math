# A tested session helper, and the vendored triage_log.py retired

- **Date:** 2026-11-29
- **Status:** Draft
- **Backlog rows:** "mutation gate: inline sqlite programs in the Python Makefile template" (P3) and "Retire the vendored `.claude/scripts/triage_log.py`" (P3)

Two independent changes, two PRs, no ordering dependency. PR1 goes first only because it can auto-merge.

## Problem

**PR1.** `.claude/scripts/triage_log.py` was vendored because the shared `~/.claude/scripts/triage_log.py` resolved its output directory through a symlink into ai-config. The shared copy now resolves the calling repo's main checkout through `telemetry_path.py`. Session-named files (the shared copy's naming; the vendored copy names files by timestamp) are in math's `.claude/triage-log/` with modification times from 2026-10-25 to 2026-11-29, so the shared script is the one in use. `git grep -ln triage_log` (tracked files) finds the copy, its test, two lines of `pre_push.bats` that use it as a sample path, prose, and a frozen snyk fixture. No workflow, hook or Makefile calls it. It is the only tracked file in `.claude/scripts/`, so the pyright, hook and CI plumbing for that directory has no other subject.

**PR2.** `scripts/crate_templates/python/Makefile` embeds three `python3 -c` sqlite programs: the `WEAKENING_JOB` trim in `MUTANTS_BODY`, and the cut-to-PR-jobs and job count in `WEAKENING_BODY`. They sit under make, single-quoted shell and double-quoted Python quoting, and have no unit tests. Two of them fail open on a bad input:

- `sqlite3.connect` creates a missing file, so a wrong path is an empty database rather than a named error. The query then fails with `no such table`, so today's verdict is still red; the message does not name the cause.
- The cut prints the count of surviving rows. If the PR session's job ids were absent from the executed session, the count is 0 and the recipe prints `R16: the PR adds no mutable lines ... nothing to check` and stays green. Both files are copies of one session today, so this is a latent shape, not an observed failure.

## Design

### PR1: delete

Delete the copy and `tests/test_triage_log.py`. Remove `.claude/scripts` from `pyrightconfig.json` `include`, `tests/test_root_pyright_scope.py`, the `scripts/pre-push` root trigger, the `scripts/pre-commit` root-python trigger, and `scripts.yml` `paths`, with the bats case for each hook. Update `README.md` and `CLAUDE.md`. Append a dated note to ADR-0027; do not rewrite its body.

The pyright `exclude` list and its pinning assertion stay: they cost nothing and the assertion still pins the config. The comments that call the list load-bearing are corrected.

Accepted cost: a future `.py` placed in `.claude/scripts/` is not type-checked until someone restores the entry. The operator accepted this on 2026-11-29. Measured in a clone with both files deleted: root pyright reports 0 errors with and without the `include` entry.

### PR2: `scripts/cosmic_ray_session.py`

Standard library only, one file, the shape of `scripts/cosmic_ray_shard.py`. Errors go to stderr. Every failure exits 1 and leaves the session unchanged.

| Subcommand | Action | stdout |
| --- | --- | --- |
| `trim-job <session> <operator>@<occurrence>` | keep that one job in `mutation_specs` and `work_items` | nothing |
| `keep-jobs <session> <from>` | delete jobs not in `<from>`'s `mutation_specs` from `work_results`, `work_items`, `mutation_specs` | remaining `work_items` count |
| `count <session>` | read only | `work_items` count |

The recipe calls replace the three `python3 -c` programs one for one, keeping `|| exit 64` after the trim and `|| exit 1` after the other two. The ten rendered Makefiles follow from `scripts/render_crate_files.py --write`.

Two behaviour changes, both fail-closed: a missing session file is an error naming the path, and `keep-jobs` fails when any `<from>` job is absent from the session.

`trim-job` does not refuse a session that already holds results, because the program it replaces does not.

The bats python3 stub dispatches on the SQL text of the inline programs (`*ATTACH*`, `*mutation_specs*`, `*work_items*`); it dispatches on the subcommand instead. In `STUB_INIT_SQL` mode it executes the real helper, so the existing R16 and `JOB=` cases become integration tests of it.

The new file matches `scripts/cosmic_ray_*.py` in `GATE_SCRIPT_GLOBS`, so later edits to it are items without a gate change. `PY_WEAKENING_PATHS` gains it, so editing it runs the weakening canary. `mutation-gate-items` is red on PR2 by design; the operator admin-merges. `ITEMS_GATE_PATHS` is untouched, so the `gate-hold` procedure does not apply.

### Alternatives not taken

- Subcommands in `cosmic_ray_prune.py`: vendored from ai-config and in `ITEMS_GATE_PATHS`.
- Folding the trim into `cosmic_ray_shard.py`: it refuses an executed session, which `keep-jobs` must accept.

### Not done here

`scripts/cosmic_ray_shard.py` is in neither Python canary list. It gets a Backlog row.

## Verification

Predicted, to be run at implementation:

- `python3 -m unittest tests.test_cosmic_ray_session`: OK.
- `make test-hooks`: 0 failures.
- `python3 scripts/render_crate_files.py --check` or the uniformity test: no drift.
- A real `make -C sq mutants-weakening BASE=<merge-base> JOB=<operator>@<occurrence>` on the PR2 branch exits as master's does for the same job.

## Requirements

- **R1.** `[PR1]` `.claude/scripts/triage_log.py` and `tests/test_triage_log.py` are deleted.
- **R2.** `[PR1]` `pyrightconfig.json` `include` is `["scripts", "tests"]` and its `exclude` is unchanged; `tests/test_root_pyright_scope.py` pins both and its pathspecs are `["tests/*.py", "scripts/*.py"]`.
- **R3.** `[PR1]` The string `.claude/scripts/` is removed from the trigger regex in `scripts/pre-push`, the trigger regex in `scripts/pre-commit` and the `paths` list in `.github/workflows/scripts.yml`, and the bats case asserting it in `pre_push.bats` and in `pre_commit.bats` is deleted.
- **R4.** `[PR1]` `README.md` and `CLAUDE.md` no longer describe `.claude/scripts` as root-scope Python or mention the vendored `triage_log.py`, and ADR-0027 gains a note dated 2026-11-29 saying that `.claude/scripts` left the scope, with its existing body unchanged.
- **R5.** `[PR1]` The `pre_push.bats` case using `tests/test_triage_log.py` as its sample path uses a path that exists.
- **R6.** `[PR2]` `scripts/cosmic_ray_session.py trim-job <session> <operator>@<occurrence>` deletes every other job from `mutation_specs` and `work_items`; when the count of matching specs is not exactly one it prints `error: JOB <operator>@<occurrence> is not a mutant of this session` on stderr and exits 1; an argument without `@` or with a non-decimal occurrence also exits 1 with a message.
- **R7.** `[PR2]` `keep-jobs <session> <from>` deletes from `work_results`, `work_items` and `mutation_specs` every job absent from `<from>`'s `mutation_specs`, prints the remaining `work_items` count, and exits 1 with a message when any `<from>` job is absent from the session's `mutation_specs` or `work_items`; an empty `<from>` prints `0` and exits 0.
- **R8.** `[PR2]` `count <session>` prints the `work_items` count and leaves the session file byte-identical.
- **R9.** `[PR2]` Every subcommand exits 1 with a message naming the path when a named file does not exist, creates no file, exits 1 on a file that is not a cosmic-ray session, and leaves the session's rows unchanged on every failure.
- **R10.** `[PR2]` `scripts/crate_templates/python/Makefile` contains no `python3 -c`, calls `cosmic_ray_session.py` `trim-job`, `keep-jobs` and `count` in place of the three programs with `|| exit 64` after `trim-job` and `|| exit 1` after the other two, and the ten rendered Makefiles match it.
- **R11.** `[PR2]` The bats python3 stub dispatches on `cosmic_ray_session.py` subcommands and runs the real helper when `STUB_INIT_SQL` is set.
- **R12.** `[PR2]` `PY_WEAKENING_PATHS` in `scripts/mutation-pr-detect.sh` lists `scripts/cosmic_ray_session.py` and the count test expects six entries.
- **R13.** `[PR2]` `tests/test_cosmic_ray_session.py` covers each subcommand's success, each R6 to R9 failure, and pins specific non-zero counts derived from the committed `tests/fixtures/cosmic_ray/*.sqlite` files.
- **V1.** PR2: a real `make mutants-weakening` run with `JOB=` on one project gives the same verdict on the branch and on master.
- **V2.** PR1: root `pyright` reports 0 errors on the branch.
- **V3.** After each merge its Backlog row is removed, and `cosmic_ray_shard.py`'s absence from the canary lists has a Backlog row.
- **N1.** `scripts/cosmic_ray_prune.py`, `scripts/mutation_gate_items.py` and `scripts/cosmic_ray_shard.py` are not edited.
- **N2.** The recipe's control flow, exit codes and printed messages do not change, other than the two fail-closed cases named in Design.
- **N3.** No new dependencies.
