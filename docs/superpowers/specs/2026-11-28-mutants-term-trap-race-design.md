# Mutants recipes lose their cleanup when a second SIGTERM lands as cleanup starts

- **Date:** 2026-11-28
- **Status:** Approved (revision 4)
- **Approved:** 2026-11-28
- **Backlog:**
  - P1 "bats flake: process-group SIGTERM test"
  - P3 "mutants-sigterm-test-flake"
  - P3 "SIGTERM tests fail under the coverage tracer in CI only (root cause)"
  - P3 "Python mutants TERM-trap test is timing-dependent"
- **Related:** ADR-0043 (core dumps off in the mutants recipes), math#212 (tracer skip), math#263 (latest CI failure), math#267 (CI probe, never merged)

## Problem

Four SIGTERM tests in `tests/scripts/makefile.bats` fail intermittently in CI:

- "make mutants removes target/mutants-tmp when the whole process group gets SIGTERM twice"
- "make mutants-diff removes target/mutants-tmp when the whole process group gets SIGTERM twice"
- "python mutants copies the session back when the whole process group gets SIGTERM"
- "python mutants-baseline removes its scratch dir when the whole process group gets SIGTERM twice"

The latest failure is math#263, `scripts.yml` run 46161901303: `not ok 300 … mutants-baseline …` with `timed out waiting for …/rm-started`. Every failure dump reads `process state in session <n>:` and lists nothing. The whole session had exited, and the cleanup `rm` never started.

Two Backlog rows misdiagnosed this:

- "mutants-sigterm-test-flake" blamed the fixed 10 s `_wait_for_file` budget. Cleanup is skipped, not slow, so the budget is not the cause.
- "SIGTERM tests fail under the coverage tracer" left the mechanism open.

The recipes are the defect, not the tests. A CI cancellation, or a `kill` of an interrupted `make mutants`, takes the same path. That leaks the scratch directory (`target/mutants-tmp`, `.mutants-tmp/<work>.*`), or loses the Python session copy-back.

### What was measured

All of these ran on 2026-11-28.

- **Local bats loop.** On Linux `claude` (48 threads, bash 5.3.9) the 4 tests ran 300 times: 200 unloaded and 100 under `bats --jobs 10` at load average 96. None failed.
- **CI probe math#267** (branch `probe/sigterm-ci`). 12 `ubuntu-latest` runners each looped `bats --jobs 4 -f SIGTERM tests/scripts/makefile.bats`, with a full `bats --recursive tests/` loop running as load. Each bash that `make` started sourced a `BASH_ENV` file that turned on timestamped xtrace.
  - Run 46172669555: 110 failing iterations out of 5853 (1.9%). All 4 tests failed at least once.
  - Run 46177123920: 66 failing iterations out of 3339, with traces. Make exited 143 in every one.
- **The traces of those 66.** In every failing recipe shell, the TERM trap's `exit 143` ran twice:
  - In 51, `cleanup` did not run.
  - In 15, `cleanup` started, and a nested `exit 143` (`bash:1`, inside the function) ended it before its own `trap "" TERM HUP INT` took effect.
  - The two `exit 143` lines are 86 µs apart in the sample read.
- **Where the second TERM comes from.** The test sends the process group one TERM. GNU make 4.4.1, on its own SIGTERM, also sends SIGTERM to its recipe child. Three probes confirmed this: TERM sent to make's pid alone reached the recipe shell, measured independently by two review lenses. The recipe bash is make's direct child. The Rust template's comment at lines 24-25 already names "a group-wide TERM plus the one make forwards to this shell". `cleanup`'s leading `trap ""` was meant to absorb that second TERM, but the window opens before it runs.
- **Where the second TERM must land to lose the cleanup.** A deterministic injector made this exact. It is a `BASH_ENV` file with `set -T` and a DEBUG trap that sends one `kill -TERM $$` at a chosen command.
  - Firing is matched on `FUNCNAME[0]` or on the first DEBUG event after arming, never on `$BASH_COMMAND`. Inside a signal trap, `$BASH_COMMAND` stays at the interrupted command (`sleep 30`), so an injector keyed on it never fires. Revision 2's "handler" leg had exactly that defect and measured nothing, as both round-2 lenses found.
  - With the current trap line, a second TERM at the TERM handler's first command left cleanup intact (cleaned 1, fired logged).
  - A second TERM at `cleanup`'s first command, before its `trap ""`, lost it (cleaned 0, fired). That happens after the EXIT trap has begun.
  - So a nested `exit` inside the TERM handler still runs the EXIT trap. The loss window is the gap between the EXIT trap starting and `cleanup` disarming.
  - With `on_signal`, a second TERM at `on_signal`'s first command gave fired 1, cleaned 1, rc 143. At `cleanup`'s first command it gave fired 1, cleaned 1.
- **The injector through the real tests.** The injector was armed once the stub reached `hang-ready` or `exec-ready`, and passed to `make` through the tests' `BASH_ENV`. On the current templates, all 4 tests above failed 12 of 12. With the new trap line rendered, they passed 12 of 12.
- **Local timing harness.** A bare `setsid bash` script gets a group TERM, then a direct TERM after a busy loop.
  - Current shape: lost 35 of 450 at spins 70, 80 and 90.
  - New shape: 0 of 450, with `cleanup` running exactly once in 500 counted runs.
  - The harness is sensitive to how it is timed. A Python-timed variant lost 0 with the old shape at every spin.
- **Ctrl-C.** The test launcher reset SIGINT to default first. Without that reset, `setsid … &` inherits SIG_IGN.
  - A group SIGINT ran `cleanup` exactly once under both shapes: bash runs the EXIT trap when an untrapped fatal signal kills it.
  - INT immediately followed by TERM was reported both ways. One lens lost 60 of 60 with the old shape and 0 of 60 with the new one. Another saw cleanup run under both. The INT path is therefore not used as the regression trigger.

### Population

- The CI figures come from `ubuntu-latest` under a synthetic loop with full-suite load.
- The injector and harness figures come from bash 5.3.9 on Linux.
- The claim covers any mutants run that receives a group TERM plus make's forward: CI cancellation, and `kill` of the make process group.
- macOS `/bin/bash` 3.2 is not measured (V3).

## Design

### The trap line

At each of the 4 template sites, replace

```
trap cleanup EXIT; trap "exit 143" TERM; trap "exit 129" HUP
```

with

```
on_signal() { trap "" TERM HUP INT; cleanup; trap - EXIT; exit "$1"; }
trap cleanup EXIT; trap "on_signal 143" TERM; trap "on_signal 129" HUP
```

`on_signal` is Makefile-escaped as `exit "$$1"` inside the recipe. In order, the handler:

1. ignores further TERM, HUP and INT;
2. runs `cleanup` itself;
3. removes the EXIT trap so `cleanup` does not run a second time;
4. exits with the first-handled signal's status. If a HUP is then followed by a TERM at `on_signal`'s first command, the nested call's 143 wins; either status is nonzero, so that is harmless.

A second TERM can arrive before the handler's first statement. It then enters a nested `on_signal`, which completes `cleanup` with signals ignored and exits; the outer handler never resumes. In every interleaving, `cleanup` runs to completion exactly once before the shell exits.

A normal exit still runs `cleanup` through the EXIT trap, and `cleanup` keeps its leading `trap "" TERM HUP INT` for that path.

### Sites

1. Rust `MUTANTS_SETUP`, `scripts/crate_templates/Makefile` line 29. Its comment at lines 24-25 changes to say the TERM/HUP traps call `on_signal`, which ignores further signals and cleans up before exiting.
2. Python `mutants-baseline`, `scripts/crate_templates/python/Makefile` line 49.
3. Python `MUTANTS_BODY` (session copy-back), line 97.
4. Python `WEAKENING_BODY`, line 197.

`python3 scripts/render_crate_files.py --write` re-renders every crate and Python project `Makefile`.

### Exit statuses

A TERM still yields 143, and a HUP 129. So `mutation-classify` and other callers see no change. INT stays untrapped: an INT still runs `cleanup` through the EXIT trap, and still exits by SIGINT.

### Why `on_signal` and not disarm-first

The disarm-first variant is `trap 'trap "" TERM HUP INT; exit 143' TERM`. It also survives a second TERM at `cleanup`'s first command (injector: fired, cleaned 1), and it was 450 of 450 clean in the harness. At the handler's first command it is unmeasured with a firing injector.

`on_signal` is chosen for two reasons:

- **Quoting.** Every recipe body is a single-quoted `bash -c '…'` string, so disarm-first needs a double-quoted trap string with escaped inner quotes in each of the 4 sites.
- **Clarity.** `on_signal` states the signal behaviour once, by name.

Both are correct; this is a readability choice.

### Tests

1. **Deterministic regression tests (new), one per fixed site.**
   - The sites:
     - Rust `make mutants`, for `MUTANTS_SETUP`; `mutants-diff` shares that line.
     - Python `mutants-baseline`.
     - Python `mutants`, for `MUTANTS_BODY` and its copy-back.
     - Python `mutants-weakening`, for `WEAKENING_BODY`. It has no SIGTERM test today.
   - **The shared helper.** A single bats helper writes the injector file: a `BASH_ENV` script with `set -T` and a DEBUG trap. When `FUNCNAME[0]` is `cleanup` and the test's ready file exists (`hang-ready` or `exec-ready`), the trap appends `$$` to `${BATS_TEST_TMPDIR}/injected` and sends one `kill -TERM $$`. It fires at most once per shell, guarded by a shell variable. A once-per-test guard would let `mutants-weakening`'s nested `bash -c "$$HEAD_BODY"` shell take the only injection and leave `WEAKENING_BODY` uninjected; external review measured that as 0/15 outer losses on the old line. The trap body uses only builtins and plain commands, because a subshell inherits the trap under `set -T` and re-fires it.
   - **Why arming waits.** A comment at the helper says why: `make mutants` runs `mutants-baseline` first, and that shell's normal-exit `cleanup` runs before the ready file exists, so the arming check keeps it uninjected.
   - **What each test asserts:** that `injected` is non-empty, so the injection really happened; then the cleanup outcome its sibling asserts. Without the `injected` check, a renamed `cleanup` or a recipe that no longer reads `BASH_ENV` would pass silently.
   - **Measured** on the 4 existing tests' scenarios: red 12 of 12 on the current templates, green 12 of 12 with the new trap line. The new set re-measures under V2.
   - **Tracer.** The tests skip under the bash-coverage tracer, which sets `BASH_ENV` itself (`scripts/run-bash-coverage.sh`). Every new test that calls `_term_group_twice` raises the count in the guard test "every _term_group_twice test skips under the bash-coverage tracer, before the call" (today `-eq 3`) by one.
2. **The existing structural test, updated.** `tests/test_mutants_cleanup_traps.py` pins the trap line per recipe (`TRAP_LINE`) and the `cleanup()` body. Today it covers Rust `mutants`/`mutants-diff` and Python `mutants`/`mutants-baseline`. The update:
   - moves `TRAP_LINE` to the new line;
   - adds a pin on the `on_signal()` body;
   - extends coverage to every Python recipe that sets `trap cleanup EXIT`;
   - asserts minimum recipe counts.
3. **The existing behavioural SIGTERM tests, unchanged.**

### Docs

- **Backlog:**
  - Remove the P1 row "bats flake: process-group SIGTERM test".
  - Remove the P3 rows "mutants-sigterm-test-flake" and "Python mutants TERM-trap test is timing-dependent". The deterministic tests kill a deleted TERM trap on every run.
  - Rewrite the P3 row "SIGTERM tests fail under the coverage tracer" to state the mechanism and keep only the open question of lifting the tracer skip.
- **CLAUDE.md:** no change.

## Known limits

- **macOS `/bin/bash` 3.2 is unmeasured** (V3). The design needs three behaviours there:
  - a TERM arriving inside a running handler nests;
  - `trap ""` inside a function takes effect at once;
  - an `exit` from a nested handler never returns into the outer one.

  If 3.2 resumed the outer handler, `cleanup` would run twice. For the Python copy-back that means a second pass after the scratch dir is gone, which is harmless but noisy. Mutants rarely run on macOS (`MUTANTS_UNCAPPED`).

- **CI cancellation timing.** A runner cancel sends SIGINT, then SIGTERM about 7.5 s later, then SIGKILL. INT starts `cleanup` through the EXIT trap. `cleanup`'s own `cp` and `rm` run with TERM, HUP and INT ignored, and its children inherit that; this was already true before the fix. A slow `cleanup` (a large `target/mutants-tmp` or the Python copy-back) that runs past the TERM still completes, because TERM is ignored by then, unless SIGKILL follows first. This window is unchanged by the fix.
- **The coverage-tracer skip (math#212) stays.** Lifting it needs its own probe under the tracer.

## Rejected alternatives

- **Longer or load-independent waits in the tests.** Cleanup is skipped, not late.
- **Retrying the SIGTERM tests** (`BATS_TEST_RETRIES`). That masks the recipe defect.
- **Trapping only EXIT, with TERM left untrapped.** The harness lost cleanup in 21 to 66 of 80 runs per spin. The TERM trap is load-bearing.
- **Stopping make from forwarding TERM.** Forwarding is GNU make's fatal-signal behaviour, and a user can send a second TERM anyway.

## Requirements

- **R1.** In `scripts/crate_templates/Makefile` and `scripts/crate_templates/python/Makefile`, every recipe body that sets `trap cleanup EXIT` also defines `on_signal() { trap "" TERM HUP INT; cleanup; trap - EXIT; exit "$$1"; }` and sets `trap "on_signal 143" TERM; trap "on_signal 129" HUP`; neither template contains `trap "exit 143" TERM` or `trap "exit 129" HUP`.
- **R2.** `python3 scripts/render_crate_files.py --check` exits 0 and `tests/test_crate_uniformity.py` passes, so every rendered crate and Python project `Makefile` carries the R1 trap line.
- **R3.** `tests/test_mutants_cleanup_traps.py` pins the line `trap cleanup EXIT; trap "on_signal 143" TERM; trap "on_signal 129" HUP;` and the `on_signal()` body of R1 in every rendered Rust `mutants` and `mutants-diff` recipe and every rendered Python recipe that sets `trap cleanup EXIT` (`mutants`, `mutants-baseline`, `mutants-diff`, `mutants-diff-plan`, `mutants-weakening`); it fails on a recipe missing either or containing `trap "exit 143" TERM`, and asserts it checked at least 26 Rust recipes (2 per crate × 13) and 50 Python recipes (5 per project × 10).
- **R4.** The four SIGTERM tests named under Problem keep their assertions unchanged.
- **R5.** `tests/scripts/makefile.bats` has one deterministic test for each fixed site (Rust `make mutants`, Python `mutants-baseline`, Python `mutants`, Python `mutants-weakening`); each passes `make` a `BASH_ENV` file written by one shared helper, which sets `set -T` and a DEBUG trap that fires at most once per shell (guarded by a shell variable, not a file), only when `FUNCNAME[0]` is `cleanup` and the test's `hang-ready` or `exec-ready` file exists, and whose body uses no subshell or command substitution; when it fires it appends `$$` to `${BATS_TEST_TMPDIR}/injected` and sends one `kill -TERM $$`; each test asserts `injected` is non-empty and that the recipe's cleanup happened (scratch dir gone, or for Python `mutants` the session copied back and the scratch dir gone); the `mutants-weakening` test additionally asserts that `injected` holds the `WEAKENING_BODY` shell's pid and the nested `MUTANTS_BODY` shell's pid, and that both the outer `weakening-<pid>.*` and the inner scratch directory are gone; each skips via `_skip_under_coverage_tracer`, and the guard test's expected count of `_term_group_twice` callers rises by the number of new tests that call it.
- **R6.** Neither `scripts/crate_templates/Makefile` nor `scripts/crate_templates/python/Makefile` contains the phrase "route a first TERM/HUP through EXIT"; the comments there say the TERM/HUP traps call `on_signal`, which ignores further signals and runs `cleanup` before exiting.
- **R7.** `docs/superpowers/README.md` no longer contains the P1 row "bats flake: process-group SIGTERM test" or the P3 rows "mutants-sigterm-test-flake" and "Python mutants TERM-trap test is timing-dependent", and its P3 row "SIGTERM tests fail under the coverage tracer" states the double-TERM mechanism and keeps lifting the tracer skip as its open item.
- **V1.** A CI probe like math#267 (12 runners, about 25 minutes, the same loop and load) run on the fixed templates records at least 2500 iterations and 0 failures.
- **V2.** On the implementing branch, the R5 tests run 10 times each green; then, one site at a time, reverting that site alone to the old trap line (and, separately, deleting its TERM trap) makes the R5 test for that site fail every run of 10 while the other sites' tests stay green; record the counts in the PR.
- **V3.** On macOS `/bin/bash` 3.2 (Mac Studio), a firing injector (matched on `FUNCNAME[0]`, logging that it fired) against the new trap line shows fired=1 and `cleanup` ran exactly once with the second TERM at `on_signal`'s first command and at `cleanup`'s first command; if it ran twice, add that to Known limits.
- **N1.** No change to `_wait_for_file` budgets or to any existing SIGTERM test's waits.
- **N2.** No test retry (`BATS_TEST_RETRIES` or similar) anywhere.
- **N3.** The `_skip_under_coverage_tracer` calls on the existing SIGTERM tests stay, and so does their guard test (its expected count may rise for R5's new callers).
- **N4.** No INT trap is added to any recipe.


## Amendments

- N4 -> No recipe gains an INT trap with a non-empty action (such as `trap "exit 130" INT` or a handler call); `trap "" INT` inside `on_signal`, which `cleanup` already sets today, is allowed. — the plan-time non-goal check found N4 ambiguous against R1's own `on_signal` string, which ignores INT while cleaning up.
- finding R5 (2026-11-28, reviewer A): DIFFERS — The four tests, shared helper, once-per-shell variable guard, FUNCNAME/ready-file condition, single kill -TERM $$, skip calls and guard count 3->7 match, but the injector appends "<$$> <WORK-or-outer>" rather than just $$, and the mutants-weakening test identifies the two shells by the WORK tag and a line count of 2, never asserting that injected holds the WEAKENING_BODY shell's pid or the nested MUTANTS_BODY shell's pid.
- R5 -> `tests/scripts/makefile.bats` has one deterministic test for each fixed site (Rust `make mutants`, Python `mutants-baseline`, Python `mutants`, Python `mutants-weakening`); each passes `make` a `BASH_ENV` file written by one shared helper, which sets `set -T` and a DEBUG trap that fires at most once per shell (guarded by a shell variable, not a file), only when `FUNCNAME[0]` is `cleanup` and the test's `hang-ready` or `exec-ready` file exists, and whose body uses no subshell or command substitution; when it fires it appends a line `<$$> <tag>` to `${BATS_TEST_TMPDIR}/injected`, where the tag is `${WORK-outer}`, and sends one `kill -TERM $$`; each test asserts `injected` is non-empty and that the recipe's cleanup happened (scratch dir gone, or for Python `mutants` the session copied back and the scratch dir gone); the `mutants-weakening` test additionally asserts that `injected` has exactly two lines, one tagged `outer` (the `WEAKENING_BODY` shell) and one tagged `weakening` (the nested `MUTANTS_BODY` shell, the only one with `WORK=weakening`), and that both the outer and the inner `weakening-*` scratch directories are gone; each skips via `_skip_under_coverage_tracer`, and the guard test's expected count of `_term_group_twice` callers rises by the number of new tests that call it. — the test identifies each shell by its WORK tag rather than by comparing pids, because neither recipe shell's pid is observable from the test (make forks them); the tag proves the same thing, that both the outer and the nested shell were injected, and V2 measured the weakening test red when either site alone was reverted.
- R5 -> `tests/scripts/makefile.bats` has one deterministic test for each fixed site (Rust `make mutants`, Python `mutants-baseline`, Python `mutants`, Python `mutants-weakening`); each passes `make` a `BASH_ENV` file written by one shared helper, which defines a shell function `__term_inject` and a shell function named `trap` that shadows the builtin: when called as `trap cleanup EXIT` while `cleanup` is defined, it redefines `cleanup` so its first command is `__term_inject`, then calls `builtin trap` with its arguments; `__term_inject` fires at most once per shell (guarded by a shell variable, not a file) and only when the test's `hang-ready` or `exec-ready` file exists, and when it fires it appends a line `<$$> <tag>` to `${BATS_TEST_TMPDIR}/injected`, where the tag is `${WORK-outer}`, and sends one `kill -TERM $$`; each test asserts `injected` is non-empty and that the recipe's cleanup happened (scratch dir gone, or for Python `mutants` the session copied back and the scratch dir gone); the `mutants-weakening` test additionally asserts that `injected` has exactly two lines, one tagged `outer` and one tagged `weakening`, and that both the outer and the inner `weakening-*` scratch directories are gone; each skips via `_skip_under_coverage_tracer`, and the guard test's expected count of `_term_group_twice` callers rises by the number of new tests that call it. — V1 on math#269 found the DEBUG-trap injector missed in 372 of 4242 CI runs: cleanup ran with no DEBUG hit, consistent with bash skipping DEBUG while a DEBUG trap is running when the TERM is handled inside one; the `trap` wrapper puts the injection at the same point (cleanup's first command) without DEBUG and had 0 failures in 4134 runs.

## Multi-Lens Review

### Round 1

Reviewed at commit: `2013989` (revision 1).

#### Goal-Fit

Finding: Worth building: a 4-site fix for a real recipe defect that closes 3 Backlog rows. Load-bearing correction: "no deterministic regression test" was false. A `BASH_ENV` with `set -T` and a DEBUG trap sending `kill -TERM $$` at `cleanup`'s first command reproduces the loss every time (old shape 0/3 cleaned; disarm-first and `on_signal` 3/3). This makes V1/V2 corroboration rather than the gate. Secondary: the rationale against disarm-first was refuted; a nested `exit` inside the TERM handler still runs the EXIT trap. Minor: the P3 row "Python mutants TERM-trap test is timing-dependent" quotes the removed trap string. Premise verified: TERM to make's pid alone reached the recipe shell (GNU make 4.4.1 forwards).
Assumption: macOS `/bin/bash` 3.2 nests a same-signal trap, applies `trap ""` at once and never resumes the outer handler; settle by running the injector on the Mac Studio under `/bin/bash`.
Disposition: operator approved 2026-11-28 ("Approved"), as suggested: Addressed in revisions 2 to 4.
#### Ergonomics

Finding: The Ctrl-C claims were wrong. A group SIGINT ran `cleanup` once under both shapes, because bash runs the EXIT trap when a default SIGINT kills it, so "`make mutants-clean` remains the remedy" was false. Group INT then TERM back to back lost cleanup 60/60 with the old shape and 0/60 with the new one. That offers a second deterministic trigger, which needs SIGINT reset in the launcher because bats starts background jobs with SIGINT ignored. R3 could pass vacuously with zero recipes, so it needs minimum counts. V2 needs evidence that the second TERM was actually delivered. The Rust template comment ("route a first TERM/HUP through EXIT") goes stale.
Assumption: CI's cancel path (SIGINT, then SIGTERM about 7.5 s later) stays safe only if the INT-triggered cleanup finishes in about 7.5 s; settle by timing `rm -rf target/mutants-tmp` after a full crate run on `ubuntu-latest`.
Disposition: operator approved 2026-11-28 ("Approved"), as suggested: Addressed in revisions 2 to 4.
#### Risk

Finding: Sound, and not over-engineered. The harness reproduced the old loss (3, 2 and 5 of 60) and showed `on_signal` clean (60/60). The INT claim in Known limits was false (an untrapped INT still ran cleanup). V2 as written ("0 losses") passes vacuously on a harness that never hits the window; a Python-timed harness lost 0 with the old shape at every spin. V2 needs the old shape losing more than 0 times as a positive control, and R3 needs counts above 0. Checked and fine: `cleanup` runs at most once, exit statuses are unchanged, TERM then INT is clean, and the TERM trap is load-bearing (EXIT-only lost 21 to 66 of 80).
Assumption: same macOS bash 3.2 question; settle with `SPINS="70 80 90" /bin/bash runner3.sh fixB.sh 150` on the Mac Studio (expect `cleaned=1` only) beside `old.sh`.
Disposition: operator approved 2026-11-28 ("Approved"), as suggested: Addressed in revisions 2 to 4.
#### Adversarial Spec Review (comparison/judge designs only)

N/A: the spec has no comparison, evaluator or ambiguous-criteria trigger.

Revision 2 responds as follows:

- **Deterministic regression tests (R5).** One sibling per SIGTERM test, using the late-armed DEBUG injector. Measured red 12/12 on the current templates and green 12/12 with the fix.
- **Corrected INT, population and disarm-first text.**
- **New and tightened requirements.** R3 gains minimum counts and R6 fixes the stale comment. The timing-dependent row is added to R7.
- **Verification.** V2 becomes a red/green count on the deterministic tests, and V3 covers macOS bash 3.2.

### Round 2

Reviewed at commit: `2983ab8` (revision 2).

#### Goal-Fit

Finding: Still worth building. R5 mapped tests to the four existing tests rather than the four fixed sites: two exercised the same `MUTANTS_SETUP` line and none covered `WEAKENING_BODY`, which has no SIGTERM test at all. The spec's "handler" injector leg never fired, because inside a signal trap `$BASH_COMMAND` stays at `sleep 30`; a firing variant showed the conclusion holds (old and fixB cleaned=1). V3 inherited the non-firing leg and would pass vacuously. Premise re-verified: TERM to make's pid alone reached the recipe (make_rc=143). R3's 26/50 match the real recipe set.
Assumption: macOS bash 3.2 nests a TERM that arrives at `on_signal`'s first command and never resumes the outer handler; settle with a firing injector under `/bin/bash` on the Mac Studio (expect cleaned=1).
Disposition: operator approved 2026-11-28 ("Approved"), as suggested: Addressed in revisions 2 to 4.
#### Ergonomics

Finding: R5 had no proof the injector fired; renaming `cleanup` to `scrub` on the fixed template gave `cleaned=1 fired=0`, a silent green. Fix: the injector writes `injected` and each test asserts it. The guard test's hard-coded `SEEN -eq 3` must rise. R6 missed `scripts/crate_templates/python/Makefile:41-42`, which carries the same phrase (25 Makefiles in all). R5 should use one shared helper with a comment on why arming waits. CI cost is negligible: about 1.2 s per test.
Assumption: in the Python `mutants` test, `mutants-baseline` finishes its normal-exit `cleanup` before `exec-ready` exists, so the one-shot injection lands in the `MUTANTS_BODY` shell; settle by logging the firing pid against the recipe shell.
Disposition: operator approved 2026-11-28 ("Approved"), as suggested: Addressed in revisions 2 to 4.
#### Risk

Finding: Same two defects: the handler-point injector never fires (every DEBUG event inside the trap reads `cmd=sleep 30`), so the Problem's handler claim and the disarm-first "cleaned 1 at both" were unmeasured, and V3 would pass vacuously; and R5 green on the new shape is indistinguishable from not firing. Fix: match on `FUNCNAME[0]` and assert an `injected` marker. With a `FUNCNAME`-matched injector, fixB gave fired=1, cleaned=1 at `on_signal`'s first command and at `cleanup`'s. Checked and clean: no leak of the `BASH_ENV` hook into stubs (none defines `cleanup`); no change to `$?`, `PIPESTATUS` or `set -eu`; the tracer sets `BASH_ENV` itself, but R5 skips under it; a deleted TERM trap is caught. HUP then TERM exits 143, not 129 (harmless; "the signal's status" is loose).
Assumption: the same bash 3.2 nesting question; settle with `inj2.sh fixB.sh fn:on_signal TERM` then `fn:cleanup` under `/bin/bash` on the Mac Studio.
Disposition: operator approved 2026-11-28 ("Approved"), as suggested: Addressed in revisions 2 to 4.
Revision 3 responds as follows:

- **R5:** retargeted to one test per fixed site (adding `mutants-weakening`), with one shared helper, a `FUNCNAME`-matched injector, an asserted `injected` marker and the guard count raised.
- **R6:** names both templates.
- **V3:** uses a firing injector.
- **Problem text:** cites only firing measurements, and the HUP-then-TERM status is stated.

The round-2 findings sit in the test apparatus (injector, marker, counts), not the design. Per the stop criterion, the next check is Phase 2's first red test rather than a third lens round.

## External Review

### Round 1 (reviewed at `f5d197d`)

Report: [round1.md](2026-11-28-mutants-term-trap-race-design.external-review/round1.md)

#### Author response

| finding | disposition | evidence | reviewer verdict | operator (Step 9) |
| ------- | ----------- | -------- | ---------------- | ----------------- |
| F1.1 | Fixed | R5: the injector fires once per shell, using a shell variable. The `mutants-weakening` test asserts both shells' pids in `injected` and that both the outer `weakening-<pid>.*` and the inner scratch dir are gone, which answers the reviewer's question: guard both. V2 reverts one site at a time and requires that site's test red. The Tests text explains why once per test fails. | unjudged | approved 2026-11-28 ("Approved") |
| F1.2 | Fixed | R5 and the Tests text: the injector body uses no subshell or command substitution, and the reason is stated. | unjudged | approved 2026-11-28 ("Approved") |
| F1.3 | Fixed | Known limits (CI cancellation) now states that `cleanup`'s `cp`/`rm` run with TERM, HUP and INT ignored, and that this predates the fix. | unjudged | approved 2026-11-28 ("Approved") |

Stopped: reviewer recommended stopping in round 1

## Spec alignment (2026-11-28)

- spec: docs/superpowers/specs/2026-11-28-mutants-term-trap-race-design.md
- anchor: b78cbda0813dc06eda116f9edbde39c9665b875d
- in scope: R1, R2, R3, R4, R5, R6, R7
- out of scope: none

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |
| R5 | A | DIFFERS | The four tests, shared helper, once-per-shell variable guard, FUNCNAME/ready-file condition, single kill -TERM $$, skip calls and guard count 3->7 match, but the injector appends "<$$> <WORK-or-outer>" rather than just $$, and the mutants-weakening test identifies the two shells by the WORK tag and a line count of 2, never asserting that injected holds the WEAKENING_BODY shell's pid or the nested MUTANTS_BODY shell's pid. | - R5 -> `tests/scripts/makefile.bats` has one deterministic test for each fixed site (Rust `make mutants`, Python `mutants-baseline`, Python `mutants`, Python `mutants-weakening`); each passes `make` a `BASH_ENV` file written by one shared helper, which sets `set -T` and a DEBUG trap that fires at most once per shell (guarded by a shell variable, not a file), only when `FUNCNAME[0]` is `cleanup` and the test's `hang-ready` or `exec-ready` file exists, and whose body uses no subshell or command substitution; when it fires it appends a line `<$$> <tag>` to `${BATS_TEST_TMPDIR}/injected`, where the tag is `${WORK-outer}`, and sends one `kill -TERM $$`; each test asserts `injected` is non-empty and that the recipe's cleanup happened (scratch dir gone, or for Python `mutants` the session copied back and the scratch dir gone); the `mutants-weakening` test additionally asserts that `injected` has exactly two lines, one tagged `outer` (the `WEAKENING_BODY` shell) and one tagged `weakening` (the nested `MUTANTS_BODY` shell, the only one with `WORK=weakening`), and that both the outer and the inner `weakening-*` scratch directories are gone; each skips via `_skip_under_coverage_tracer`, and the guard test's expected count of `_term_group_twice` callers rises by the number of new tests that call it. — the test identifies each shell by its WORK tag rather than by comparing pids, because neither recipe shell's pid is observable from the test (make forks them); the tag proves the same thing, that both the outer and the nested shell were injected, and V2 measured the weakening test red when either site alone was reverted. |

### Reviewed

- none

### Verifications

- V1: Pending: CI probe on the fix branch after the PR opens.
- V2: At 97faf53, in a scratch copy: each of the 4 sites reverted alone to the old trap line, then separately with its TERM trap deleted; the 4 R5 tests run 10x per case. The reverted site's test failed 10/10 in all 8 cases, every other test passed 10/10, except the weakening test, which also fails when MUTANTS_BODY is reverted, because its nested shell runs that body. At HEAD all 4 tests passed 10/10 (and 5/5 in Phase 3 runs).
- V3: Pending: macOS /bin/bash 3.2 run on the Mac Studio after merge.
