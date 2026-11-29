# A tested session helper, and the vendored triage_log.py retired

- **Date:** 2026-11-29
- **Status:** Approved (revision 3)
- **Approved:** 2026-11-29
- **Backlog rows:** "mutation gate: inline sqlite programs in the Python Makefile template" (P3) and "Retire the vendored `.claude/scripts/triage_log.py`" (P3)

Two independent changes, two PRs, no ordering dependency. PR1 goes first only because it can auto-merge.

## Problem

**PR1.** `.claude/scripts/triage_log.py` was vendored because the shared `~/.claude/scripts/triage_log.py` resolved its output directory through a symlink into ai-config. The shared copy now resolves the calling repo's main checkout through `telemetry_path.py`. Session-named files (the shared copy's naming; the vendored copy names files by timestamp) are in math's `.claude/triage-log/` with modification times from 2026-10-25 to 2026-11-29, so the shared script is the one in use. `git grep -ln triage_log` (tracked files) finds the copy, its test, two lines of `pre_push.bats` that use it as a sample path, prose, and a frozen snyk fixture. No workflow, hook or Makefile calls it. It is the only tracked file in `.claude/scripts/`, so the pyright, hook and CI plumbing for that directory has no other subject.

**PR2.** `scripts/crate_templates/python/Makefile` embeds three `python3 -c` sqlite programs: the `WEAKENING_JOB` trim in `MUTANTS_BODY`, and the cut-to-PR-jobs and job count in `WEAKENING_BODY`. They sit under make, single-quoted shell and double-quoted Python quoting, and have no direct unit tests. They are covered indirectly: in `STUB_INIT_SQL` mode bats runs the real trim and cut against a stub schema, and `tests/test_mutation_weakening_e2e.py` runs them with the real cosmic-ray. Measured 2026-11-29 in a clone: replacing the cut with `kept=0` in all ten Makefiles turns `test_untested_added_line_is_red_under_r16` red (18 tests OK before, 1 failure after). `count` runs on no real path in CI, which always passes `PLANNED`.

The justification is testability and readable errors, plus two guards for states that are unreachable today:

- `sqlite3.connect` creates a missing file, so a wrong path reports `no such table` instead of naming the file. The verdict is red either way.
- The cut prints the count of surviving rows. If the PR session's job ids were absent from the executed session the count would be 0, which the recipe prints as a green "nothing to check". Both files are copies of one session, so this cannot occur today.

An empty `<from>` also prints 0 and stays green. It is the legitimate "no mutable lines added" case, and this change leaves it open.

## Design

### PR1: delete

Delete the copy and `tests/test_triage_log.py`. Remove `.claude/scripts` from `pyrightconfig.json` `include`, `tests/test_root_pyright_scope.py`, `tests/test_root_python_deps.py` (docstring and `POPULATION_PATHSPECS`), the `scripts/pre-push` root trigger, the `scripts/pre-commit` root-python trigger, and `scripts.yml` `paths`, with the bats case for each hook. Update `README.md` and `CLAUDE.md`. Append a dated note to ADR-0027; do not rewrite its body.

The pyright `exclude` list and its pinning assertion stay: they cost nothing and the assertion still pins the config. The text calling the list load-bearing in `test_root_pyright_scope.py` and `CLAUDE.md` is corrected.

Follow-up outside this repo, after the merge: ai-config `docs/knowledge/math-ci.md`, `math-testing-policy.md` and `math-dependency-installation.md` describe the directory, and an ai-config Backlog row tracks the deletion. Message the ai-config session before editing there.

Accepted cost: a future `.py` placed in `.claude/scripts/` is neither type-checked nor dependency-checked, and triggers no hook or CI run, until someone restores the entry. The operator accepted this on 2026-11-29. Measured in a clone with both files deleted: root pyright reports 0 errors with and without the `include` entry.

### PR2: `scripts/cosmic_ray_session.py`

Standard library only, one file, the shape of `scripts/cosmic_ray_shard.py`. Errors go to stderr. Every failure exits 1 and leaves the session unchanged.

| Subcommand | Action | stdout |
| --- | --- | --- |
| `trim-job <session> <operator>@<occurrence>` | keep that one job in `mutation_specs` and `work_items` | nothing |
| `keep-jobs <session> <from>` | delete jobs not in `<from>`'s `mutation_specs` from `work_results`, `work_items`, `mutation_specs` | remaining `work_items` count |
| `count <session>` | read only | `work_items` count |

The recipe calls replace the three `python3 -c` programs one for one, keeping `|| exit 64` after the trim and `|| exit 1` after the other two. The ten rendered Makefiles follow from `scripts/render_crate_files.py --write`.

Two behaviour changes, both fail-closed: a missing session file is an error naming the path, and `keep-jobs` fails when any `<from>` job is absent from the session. Failures that print a traceback today print a message instead; they stay red.

`trim-job` does not refuse a session that already holds results, because the program it replaces does not.

The bats python3 stub dispatches on the SQL text of the inline programs (`*ATTACH*`, `*mutation_specs*`, `*work_items*`); it dispatches on the subcommand instead. In `STUB_INIT_SQL` mode it executes the real helper, so the existing R16 and `JOB=` cases become integration tests of it. The stub's tables hold fewer columns than cosmic-ray's, so the helper checks only the columns it uses: `mutation_specs(job_id, operator_name, occurrence)`, `work_items(job_id)`, `work_results(job_id)`.

Assertions that match SQL text must match the subcommand. One is negative and would go vacuous without failing: `_assert_no_call 'mutation_specs'` in "ignore the weakening-only variables even when exported" guards `mutants`, `mutants-diff` and `mutants-diff-plan` against a leaked `WEAKENING_JOB`.

The new file matches `scripts/cosmic_ray_*.py` in `GATE_SCRIPT_GLOBS`, so later edits to it are items without a gate change. It is not added to `PY_WEAKENING_PATHS`: the canary's two arms call only `trim-job` on a one-mutant module and `keep-jobs` on an empty cut, while `scripts.yml` already runs the canary test, the e2e test and the unit tests on any `scripts/**` change, and `ci-gate.sh` blocks on it. `mutation-gate-items` is red on PR2 by design; the operator admin-merges. `ITEMS_GATE_PATHS` is untouched, so the `gate-hold` procedure does not apply.

### Alternatives not taken

- Subcommands in `cosmic_ray_prune.py`: vendored from ai-config and in `ITEMS_GATE_PATHS`.
- Folding the trim into `cosmic_ray_shard.py`: it refuses an executed session, which `keep-jobs` must accept.

### Not done here

The canary lists also omit `cosmic_ray_shard.py`; an existing Backlog row ("Python canary misses shard and sq test changes") covers it.

## Verification

Predicted, to be run at implementation:

- `python3 -m unittest tests.test_cosmic_ray_session`: OK.
- `make test-hooks`: 0 failures.
- `python3 scripts/render_crate_files.py --check` or the uniformity test: no drift.
- The seeded-defect and paired real runs in V1 and V2.

## Requirements

- **R1.** `[PR1]` `.claude/scripts/triage_log.py` and `tests/test_triage_log.py` are deleted.
- **R2.** `[PR1]` `pyrightconfig.json` `include` is `["scripts", "tests"]` and its `exclude` is unchanged; `tests/test_root_pyright_scope.py` pins both and its pathspecs are `["tests/*.py", "scripts/*.py"]`, as are `POPULATION_PATHSPECS` in `tests/test_root_python_deps.py`; no comment or docstring in either test calls `.claude/scripts` part of the scope or the `exclude` list load-bearing.
- **R3.** `[PR1]` The `.claude/scripts` alternative is removed from the trigger regex in `scripts/pre-push` (`^\.claude/scripts/`) and in `scripts/pre-commit` (`\.claude/scripts`, and the comment above it), and the `.claude/scripts/**` entry from the `paths` list in `.github/workflows/scripts.yml`, and the bats case asserting it in `pre_push.bats` and in `pre_commit.bats` is deleted.
- **R4.** `[PR1]` `README.md` and `CLAUDE.md` no longer describe `.claude/scripts` as root-scope Python or mention the vendored `triage_log.py`, and ADR-0027 gains a note dated 2026-11-29 saying that `.claude/scripts` left the scope, with its existing body unchanged.
- **R5.** `[PR1]` The `pre_push.bats` case using `tests/test_triage_log.py` as its sample path uses a path that exists.
- **R6.** `[PR2]` `scripts/cosmic_ray_session.py trim-job <session> <operator>@<occurrence>` deletes every other job from `mutation_specs` and `work_items`; when the count of matching specs is not exactly one it prints `error: JOB <operator>@<occurrence> is not a mutant of this session` on stderr and exits 1; an argument without `@`, with an empty operator, or whose occurrence is not one or more ASCII digits also exits 1 with a message; leading zeros are accepted (`@03` selects occurrence 3), and a digit string too large for `int()` or for an SQLite integer gives the "is not a mutant of this session" message without a traceback.
- **R7.** `[PR2]` `keep-jobs <session> <from>` deletes from `work_results`, `work_items` and `mutation_specs` every job absent from `<from>`'s `mutation_specs`, prints the remaining `work_items` count, and exits 1 with a message when any `<from>` job is absent from the session's `mutation_specs` or `work_items`; an empty `<from>` prints `0` and exits 0.
- **R8.** `[PR2]` `count <session>` prints the `work_items` count and leaves the session file byte-identical.
- **R9.** `[PR2]` Every subcommand exits 1 with a message naming the path when a named file does not exist, creates no file, exits 1 with a message when the file is not SQLite or lacks a table or column the subcommand uses (`mutation_specs(job_id, operator_name, occurrence)`, `work_items(job_id)`, `work_results(job_id)`; no other column is required), and leaves the session's rows unchanged on every failure.
- **R10.** `[PR2]` `scripts/crate_templates/python/Makefile` contains no `python3 -c`, calls `cosmic_ray_session.py` `trim-job`, `keep-jobs` and `count` in place of the three programs with `|| exit 64` after `trim-job` and `|| exit 1` after the other two, and the ten rendered Makefiles match it.
- **R11.** `[PR2]` The bats python3 stub dispatches on `cosmic_ray_session.py` subcommands, runs the real helper for `trim-job`, `keep-jobs` and `count` when `STUB_INIT_SQL` is set, can make `keep-jobs` and `count` each fail by an environment variable, and no assertion in `makefile.bats` matches `ATTACH`, `mutation_specs` or `work_items` in a logged call; the "ignore the weakening-only variables even when exported" case asserts no call to `cosmic_ray_session.py trim-job`.
- **R12.** `[PR2]` A bats case runs `mutants-weakening` with `STUB_INIT_SQL`, `MUTANT_SHARD` and no `PLANNED`, and asserts `planned: 3 (from session)`; a second makes `keep-jobs` fail and asserts a non-zero status and no `mutation_weakening.py judge` call; a third makes `count` fail with no `PLANNED` and asserts a non-zero status and no `mutation_weakening.py replay` call.
- **R13.** `[PR2]` `tests/test_cosmic_ray_session.py` covers each subcommand's success, each R6 to R9 failure, and pins specific non-zero counts derived from the committed `tests/fixtures/cosmic_ray/*.sqlite` files.
- **V1.** PR2, seeded defects: each of these turns a named test red and is then reverted: `trim-job` deletes nothing; `keep-jobs` deletes nothing; `keep-jobs` always prints 0; `count` always prints 0; `-u WEAKENING_JOB` removed from the `mutants` recipe; `|| exit 1` removed after `keep-jobs`; `|| exit 1` removed after `count`.
- **V2.** PR2, paired real run on master and on the branch, each with one scratch commit adding the same untested mutable line to `sq/sq.py`: `make -C sq mutants-weakening BASE=<parent>` once with `JOB=` naming a `core/NumberReplacer` mutant on the added line and once with `MUTANT_SHARD=0/1` and no `PLANNED`. Master and branch give the same exit status on each run; the shard run prints the same non-zero `planned: N (from session)` and is red under R16 on both.
- **V3.** PR1: CI's root pyright test, at the pinned engine, passes on the branch, including its files-analysed equality.
- **V4.** After each merge its Backlog row is removed and the ai-config follow-up named in Design is sent.
- **N1.** `scripts/cosmic_ray_prune.py`, `scripts/mutation_gate_items.py` and `scripts/cosmic_ray_shard.py` are not edited.
- **N2.** The recipe's control flow, exit codes and printed messages do not change, other than the two fail-closed cases named in Design and the text printed on a failure that is red both before and after.
- **N3.** No new dependencies.

## Multi-Lens Review

Reviewed at commit: `71a721c` (Step 7 self-review commit, before Step 8 dispatch). Revision 2 responds to it.

### Goal-Fit

Finding: PR1 worth building; PR2 worth building as a testability refactor, its fail-closed framing overclaimed. R12 (canary list entry) is decoration by the reads-it test. The `cosmic_ray_shard.py` Backlog row already exists. PR1 misses `tests/test_root_python_deps.py` and leaves ai-config knowledge stale. V1 cannot detect a broken `keep-jobs` or `count`. Revision 2: framing corrected, canary entry dropped, duplicate row dropped, file added, follow-up named, V1 replaced.
Assumption: every job in `pr.sqlite` is in the executed session; the lens is fairly confident it holds and found no more uncertain candidate. V2's shard run exercises it.
Disposition: Addressed (operator, 2026-11-29: "spec approved", to a question naming all three blocks as Addressed with no lens re-run).

### Ergonomics

Finding: same missed file and knowledge text; R11 silently disarms the negative assertion in `makefile.bats`; V1 exercises almost none of PR2; R9's "not a session" undefined and constrained by the stub schema. Revision 2: R2, R9, R11, V1 and V2 changed; R12 now pins `count`.
Assumption: bats under `STUB_INIT_SQL` can run the real helper with no stub-schema change. R9 now limits the required columns to those the stub has; confirmed or refuted by the first PR2 red test.
Disposition: Addressed (operator, 2026-11-29: "spec approved", to a question naming all three blocks as Addressed with no lens re-run).

### Risk

Finding: swap is behaviour-equivalent on the CI path. Missed file; Problem section contradicted itself on fail-open; R6 could reject `@03`, contradicting N2; V1 cannot fail; same vacuous assertion. Revision 2: all five changed.
Assumption: the remaining tests go red if `keep-jobs` wrongly keeps zero on a real session. Confirmed: forcing `kept=0` turned `test_untested_added_line_is_red_under_r16` red.
Disposition: Addressed (operator, 2026-11-29: "spec approved", to a question naming all three blocks as Addressed with no lens re-run).

### Adversarial Spec Review (comparison/judge designs only)

N/A. Spec has no comparison/evaluator/ambiguous-criteria trigger.

## External Review

### Round 1 (reviewed at `604f954063b1cfd00d1ac1d0f8751cb28ac8a2d1`)

Report: [round1.md](2026-11-29-session-helper-and-triage-retirement-design.external-review/round1.md)

#### Author response

| finding | disposition | evidence | reviewer verdict | operator (Step 9) |
| ------- | ----------- | -------- | ---------------- | ----------------- |
| F1.1 | Fixed | R11 failure variables, two R12 bats cases, two V1 seeded defects | unjudged | |
| F1.2 | Fixed | N2 and the Design paragraph cover failure text | unjudged | |
| F1.3 | Fixed | R6 oversized occurrence gives the message (R13 covers each R6 failure) | unjudged | |
| F1.4 | Fixed | R3 names the exact regex alternatives | unjudged | |
| F1.5 | Fixed | V2 names the `JOB=` mutant | unjudged | |

Stopped: reviewer recommended stopping in round 1

## Spec alignment (2026-11-29, PR1)

- spec: docs/superpowers/specs/2026-11-29-session-helper-and-triage-retirement-design.md
- anchor: 5e3c3c45ea0165f2482643f67debd73e56588f25
- in scope: R1, R2, R3, R4, R5
- out of scope: R6, R7, R8, R9, R10, R11, R12, R13

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |

### Reviewed

- none

### Verifications

- V1: no evidence recorded
- V2: no evidence recorded
- V3: no evidence recorded
- V4: no evidence recorded

## Amendments

- finding R6 (2026-11-29, PR2, reviewer B): DIFFERS — All else matches, but the implementation skips the query and reports 'is not a mutant of this session' for any digit string longer than MAX_DIGITS = 18 (after leading zeros), so a 19-digit occurrence from 10^18 to 9223372036854775807, which fits int() and an SQLite integer, is refused even when exactly one spec matches; the requirement gives that treatment only to digit strings too large for those types (practically unreachable occurrences).
- R6 -> `scripts/cosmic_ray_session.py trim-job <session> <operator>@<occurrence>` deletes every other job from `mutation_specs` and `work_items`; when the count of matching specs is not exactly one it prints `error: JOB <operator>@<occurrence> is not a mutant of this session` on stderr and exits 1; an argument without `@`, with an empty operator, or whose occurrence is not one or more ASCII digits also exits 1 with a message; leading zeros are accepted (`@03` selects occurrence 3), and a digit string longer than 18 digits after leading zeros are stripped gives the "is not a mutant of this session" message without a traceback. — 18 digits is the longest length whose every value fits an SQLite integer, so one length test replaces a range check; no session holds an occurrence near 10^18.

## Spec alignment (2026-11-29, PR2)

- spec: docs/superpowers/specs/2026-11-29-session-helper-and-triage-retirement-design.md
- anchor: 5e3c3c45ea0165f2482643f67debd73e56588f25
- in scope: R6, R7, R8, R9, R10, R11, R12, R13
- out of scope: R1, R2, R3, R4, R5

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |
| R6 | B | DIFFERS | All else matches, but the implementation skips the query and reports 'is not a mutant of this session' for any digit string longer than MAX_DIGITS = 18 (after leading zeros), so a 19-digit occurrence from 10^18 to 9223372036854775807, which fits int() and an SQLite integer, is refused even when exactly one spec matches; the requirement gives that treatment only to digit strings too large for those types (practically unreachable occurrences). | - R6 -> `scripts/cosmic_ray_session.py trim-job <session> <operator>@<occurrence>` deletes every other job from `mutation_specs` and `work_items`; when the count of matching specs is not exactly one it prints `error: JOB <operator>@<occurrence> is not a mutant of this session` on stderr and exits 1; an argument without `@`, with an empty operator, or whose occurrence is not one or more ASCII digits also exits 1 with a message; leading zeros are accepted (`@03` selects occurrence 3), and a digit string longer than 18 digits after leading zeros are stripped gives the "is not a mutant of this session" message without a traceback. — 18 digits is the longest length whose every value fits an SQLite integer, so one length test replaces a range check; no session holds an occurrence near 10^18. |

### Reviewed

- none

### Verifications

- V1: 2026-11-29: every V1 seeded defect turned a named bats or unit test red (spec review at f6b9704: keep-jobs no exit -> case 136; count no exit -> 137; -u WEAKENING_JOB -> the ignore case; trim no-op -> 144; keep-jobs no-op -> 127, 129; keep-jobs/count always 0 -> 128, 129, 135).
- V2: Running at PR time; recorded in the PR body before merge.
- V3: no evidence recorded
- V4: no evidence recorded
