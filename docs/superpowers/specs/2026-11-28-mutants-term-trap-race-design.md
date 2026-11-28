# Mutants recipes lose their cleanup when a second SIGTERM re-enters the TERM trap

- **Date:** 2026-11-28
- **Status:** Draft
- **Backlog:** P1 "bats flake: process-group SIGTERM test"; P3 "mutants-sigterm-test-flake"; P3 "SIGTERM tests fail under the coverage tracer in CI only (root cause)"
- **Related:** ADR-0043 (core dumps off in the mutants recipes), math#212 (tracer skip), math#263 (latest CI failure)

## Problem

Four SIGTERM tests in `tests/scripts/makefile.bats` fail intermittently in CI:

- "make mutants removes target/mutants-tmp when the whole process group gets SIGTERM twice"
- "make mutants-diff removes target/mutants-tmp when the whole process group gets SIGTERM twice"
- "python mutants copies the session back when the whole process group gets SIGTERM"
- "python mutants-baseline removes its scratch dir when the whole process group gets SIGTERM twice"

The latest failure is math#263, `scripts.yml` run 46161901303, `not ok 300 … mutants-baseline …`, `timed out waiting for …/rm-started`. Every failure dump reads `process state in session <n>:` followed by nothing. The whole session has exited, and the cleanup `rm` never started.

Two Backlog rows misdiagnose this:

- "mutants-sigterm-test-flake" blames the fixed 10 s `_wait_for_file` budget. The budget is not the cause, because cleanup is skipped, not slow.
- "SIGTERM tests fail under the coverage tracer" lists the mechanism as open.

### What was measured

All measurements below ran on 2026-11-28.

- **Local, through bats, on Linux `claude` (48 threads, bash 5.3.9).** The 4 tests ran 300 times: 200 unloaded and 100 with `bats --jobs 10` at load average 96. None failed. A bats-level local loop cannot reproduce the flake.
- **CI probe math#267, a throwaway branch `probe/sigterm-ci` that was never merged.** It ran 12 `ubuntu-latest` runners. Each runner looped `bats --jobs 4 -f SIGTERM tests/scripts/makefile.bats` while a full `bats --recursive tests/` loop ran underneath as load. Every bash that `make` started sourced a `BASH_ENV` file that enabled timestamped xtrace.
  - Run 46172669555: 110 failing iterations of 5853, about 1.9%. All 4 tests failed: 40 copy-back, 31 `mutants`, 24 `mutants-diff`, 16 `mutants-baseline`. The traces were lost to a probe bug.
  - Run 46177123920: 66 failing iterations of 3339, with traces captured. Every one had make exit status 143.
- **The traces of those 66 failures.** In every failing recipe shell, the TERM trap `exit 143` ran twice.
  - In 51, `cleanup` never ran. The trace ends `exit 143`, `exit 143`.
  - In 15, `cleanup` started and a nested `exit 143` (`bash:1`, inside the function) aborted it before its `trap "" TERM HUP INT` took effect.
  - In the sample shown, the two `exit 143` lines are 86 µs apart.
- **The source of the second TERM.** The test sends the process-group TERM. GNU make, on its own SIGTERM, also sends SIGTERM to its recipe child. The recipe bash is make's direct child, as the trace shows. So the recipe shell receives two TERMs within microseconds. A CI cancellation or a Ctrl-C reaches the same path, so this is a recipe defect, not a test artifact.
- **Local mechanism harness.** The scripts are in the session scratchpad. A minimal `setsid bash` script with the current trap shape gets a group TERM and then, after a busy loop of N iterations, a direct TERM.
  - Current shape: N=60..100 lost the cleanup in 4% to 12% of runs. N=70/80/90 lost 35 of 450.
  - Fix B below: 450 of 450 clean, and `cleanup` ran exactly once in all 500 counted runs.
  - The disarm-first variant: 450 of 450 clean.

### Population

- The CI figures cover `ubuntu-latest` runners under a synthetic loop with full-suite load. The claim covers every interrupted mutants run: CI cancellation, a group TERM, or a Ctrl-C followed by TERM.
- The local harness covers bash 5.3.9 on Linux. macOS bash 3.2 is not measured; there `on_signal` uses only POSIX trap semantics.

## Design

### The trap shape

At each of the 4 template sites, replace

```
trap cleanup EXIT; trap "exit 143" TERM; trap "exit 129" HUP
```

with

```
on_signal() { trap "" TERM HUP INT; cleanup; trap - EXIT; exit "$1"; }
trap cleanup EXIT; trap "on_signal 143" TERM; trap "on_signal 129" HUP
```

The handler first ignores further TERM, HUP and INT. It then runs `cleanup` itself, removes the EXIT trap so `cleanup` does not run a second time, and exits with the signal's status.

Suppose a second TERM arrives before the handler's first statement. It enters a nested `on_signal`, which completes `cleanup` with signals ignored and exits. The outer handler never resumes. So whichever handler instance exits has finished `cleanup` exactly once.

A normal exit still runs `cleanup` through the EXIT trap. `cleanup` keeps its own leading `trap "" TERM HUP INT` for that path.

### Sites

The 4 template sites:

1. Rust `MUTANTS_SETUP` in `scripts/crate_templates/Makefile`, line 29.
2. Python `mutants-baseline` in `scripts/crate_templates/python/Makefile`, line 49.
3. Python `MUTANTS_BODY` (session copy-back), line 97.
4. Python `WEAKENING_BODY`, line 197.

Every crate and Python project `Makefile` is rendered from these templates with `python3 scripts/render_crate_files.py --write`.

### Exit statuses

A TERM still yields 143 and a HUP still yields 129, so callers and the `mutation-classify` reading of exit codes see no change. INT keeps today's behaviour: it has no trap, and its default action ends bash.

### Why not the disarm-first variant

The alternative is `trap 'trap "" TERM HUP INT; exit 143' TERM`. A second TERM landing between the handler starting and its first statement would still nest an `exit` and skip the EXIT trap. The variant passed the local harness, but it leaves that window open by construction. `on_signal` closes it.

### Tests

The window is about 50 µs, and no deterministic bats trigger was found: a `BASH_ENV` DEBUG trap that signals the shell itself did not interleave. The design therefore relies on:

- **The existing structural test, updated.** `tests/test_mutants_cleanup_traps.py` already pins the trap line per recipe (`TRAP_LINE`) and the `cleanup()` body for Rust `mutants`/`mutants-diff` and Python `mutants`/`mutants-baseline`. It moves to the new line, adds a pin for the `on_signal()` body, and extends to every Python recipe that uses `MUTANTS_BODY` or `WEAKENING_BODY`; its mutation cases (a removed TERM trap, a missing leading ignore) follow the new strings.
- **The existing behavioural tests, unchanged.** Their assertions were right: cleanup must run, and a second TERM during cleanup must not abort it.
- **The CI probe as verification (V1).**

### Docs

- **Backlog.** Remove the P1 "bats flake: process-group SIGTERM test" row and the P3 "mutants-sigterm-test-flake" row. Rewrite the P3 "SIGTERM tests fail under the coverage tracer" row to state the mechanism and keep only the open question of lifting the tracer skip.
- **CLAUDE.md:** no change. It says nothing about the trap shape.

## Known limits

- **No deterministic regression test of the race itself.** A revert to the old trap shape is caught by the structural test, not by behaviour.
- **INT remains untrapped.** A lone Ctrl-C still ends the recipe shell without cleanup, as today; `make mutants-clean` remains the remedy.
- **The coverage-tracer skip (math#212) stays.** The tracer slows bash and widened the same window. Lifting the skip needs its own probe under the tracer.

## Rejected alternatives

- **Longer or load-independent waits in the tests** (the "mutants-sigterm-test-flake" row). Cleanup is skipped, not late, so no wait length fixes it.
- **Retrying the SIGTERM tests** (`BATS_TEST_RETRIES`). It would mask the recipe defect, and also a deleted trap, which today fails only 6 of 10 runs.
- **Stopping make from forwarding TERM**, for example with `.NOTPARALLEL` or `exec`. Forwarding is GNU make's fatal-signal behaviour, and the recipe must survive any second TERM anyway, such as a user pressing Ctrl-C twice.

## Requirements

- **R1.** In `scripts/crate_templates/Makefile` and `scripts/crate_templates/python/Makefile`, every recipe that sets `trap cleanup EXIT` defines `on_signal() { trap "" TERM HUP INT; cleanup; trap - EXIT; exit "$1"; }` (with `$$` escaping inside the Makefile) and sets `trap "on_signal 143" TERM; trap "on_signal 129" HUP`; the string `trap "exit 143" TERM` and `trap "exit 129" HUP` appear in neither template.
- **R2.** Every rendered crate and Python project `Makefile` equals its template rendering (`python3 scripts/render_crate_files.py --check` exits 0 and `tests/test_crate_uniformity.py` passes), so all of them carry the R1 trap shape.
- **R3.** `tests/test_mutants_cleanup_traps.py` pins, for every rendered Rust `mutants` and `mutants-diff` recipe and every rendered Python recipe that sets `trap cleanup EXIT` (`mutants`, `mutants-baseline`, `mutants-diff`, `mutants-diff-plan`, `mutants-weakening`), the line `trap cleanup EXIT; trap "on_signal 143" TERM; trap "on_signal 129" HUP;` and the body `on_signal() { trap "" TERM HUP INT; cleanup; trap - EXIT; exit "$1"; }` (Makefile-escaped), and fails on a recipe missing either or still containing `trap "exit 143" TERM`.
- **R4.** The four SIGTERM tests named under Problem keep their assertions unchanged.
- **R5.** `docs/superpowers/README.md` no longer contains the P1 row "bats flake: process-group SIGTERM test" or the P3 row "mutants-sigterm-test-flake", and its P3 row "SIGTERM tests fail under the coverage tracer" states the double-TERM mechanism and keeps lifting the tracer skip as the open item.
- **V1.** A CI probe like math#267 (12 runners, about 25 minutes, the same loop and load) run on the fixed templates records at least 2500 iterations and 0 failures.
- **V2.** The local mechanism harness, with the new trap shape, loses cleanup 0 times in at least 450 runs at busy-loop spins 70, 80 and 90.
- **N1.** No change to `_wait_for_file` budgets or to any SIGTERM test's waits.
- **N2.** No test retry (`BATS_TEST_RETRIES` or similar) anywhere.
- **N3.** The `_skip_under_coverage_tracer` calls and their guard test stay.
- **N4.** No INT trap is added to any recipe.
