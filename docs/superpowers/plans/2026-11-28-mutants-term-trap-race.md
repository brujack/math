# Mutants TERM-trap race Implementation Plan

> **Status: DONE** — merged as math#268 (37c0c6a, 2026-11-28). V1, V2 and V3 passed (V3: Mac Studio /bin/bash 3.2.57, new line 20/20 clean, old line red 20/20; evidence on math#268).

spec: docs/superpowers/specs/2026-11-28-mutants-term-trap-race-design.md

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The mutants recipes always run their cleanup when a second SIGTERM arrives, proved by deterministic bats tests.

**Architecture:** The 4 template trap sites gain `on_signal()`, which ignores further signals, runs `cleanup` and exits; `render_crate_files.py --write` spreads it to 23 Makefiles. A late-armed `BASH_ENV` DEBUG-trap injector makes the second TERM land at `cleanup`'s first command, so one bats test per site is red on the old line and green on the new.

**Tech Stack:** GNU make, bash 5.3, bats-core, Python `unittest`.

## Global Constraints

- Work only in the worktree `.worktrees/term-trap` (branch `fix/mutants-term-trap`). Stage exact paths; no `git add -A`/`.`/`-u`, no `--no-verify`, `--amend`, `git stash` or `git config`.
- Tools: `../../.venv/bin/{python3,ruff,pyright}`; `make lint` needs `PATH="$PWD/../../.venv/bin:$HOME/.local/bin:$PATH"`. Run every `bats`/`make` gate with `< /dev/null`.
- Edit templates only (`scripts/crate_templates/Makefile`, `scripts/crate_templates/python/Makefile`), then `python3 scripts/render_crate_files.py --write`; never hand-edit a rendered Makefile.
- Exact strings (spec R1, R3):
  - `on_signal` in a recipe: `on_signal() { trap "" TERM HUP INT; cleanup; trap - EXIT; exit "$$1"; };`
  - trap line: `trap cleanup EXIT; trap "on_signal 143" TERM; trap "on_signal 129" HUP;`
  - neither template may contain `trap "exit 143" TERM` or `trap "exit 129" HUP` after Task 2.
- Non-goals: no change to `_wait_for_file` budgets or to the 4 existing SIGTERM tests' waits or assertions; no `BATS_TEST_RETRIES`; keep every `_skip_under_coverage_tracer` call; no INT trap.
- The full root `make test` is run once by the orchestrator after Task 2.

---

### Task 1: Deterministic second-TERM tests (red on the current templates)

```yaml-task
id: 1
description: Add the shared BASH_ENV injector helper and one deterministic second-TERM bats test per fixed site, red on the current trap line; raise the tracer guard count
role: executor
model: sonnet
tdd: required
requirements: [R4, R5]
acceptance:
  - cmd: 'bash -c ''out=$(bats -f "second TERM lands as cleanup starts" tests/scripts/makefile.bats </dev/null 2>&1); printf "%s\n" "$out" | tail -12; [ "$(printf "%s\n" "$out" | grep -c "^not ok")" -eq 4 ]'''
    exit_code: 0
  - cmd: 'bash -c ''bats -f "every _term_group_twice test skips" tests/scripts/makefile.bats </dev/null'''
    exit_code: 0
    stdout_match: '^ok 1 '
  - cmd: 'bash -c ''PATH="$PWD/../../.venv/bin:$HOME/.local/bin:$PATH" make lint < /dev/null'''
    exit_code: 0
max_retries: 3
files_touched: [tests/scripts/makefile.bats]
depends_on: []
```

**Helper.** Add `_write_term_injector <file>` near `_term_group_twice`. It writes a `BASH_ENV` script with exactly this behaviour:

- `set -T`.
- A DEBUG trap that, only when `${FUNCNAME[0]-}` is `cleanup`, the shell variable `__term_injected` is unset, and `${BATS_TEST_TMPDIR}/hang-ready` or `${BATS_TEST_TMPDIR}/exec-ready` exists, does three things: sets `__term_injected=1`, appends `$$` to `${BATS_TEST_TMPDIR}/injected`, and runs `kill -TERM $$`.
- Firing at most once **per shell** is deliberate. `mutants-weakening` runs a nested `bash -c "$$HEAD_BODY"`, and both shells must be injected.
- The trap body uses only `[[ ]]`, assignments, `printf >>` and `kill`: no `( )`, `$( )` or pipes. A subshell inherits the trap under `set -T` and re-fires it.

Comment the helper. Say why arming waits for the ready file: `make mutants` runs `mutants-baseline` first, and that shell's normal-exit `cleanup` must stay uninjected. Say why the injection is per shell.

**Tests.** Name them `"<target> cleans up when a second TERM lands as cleanup starts"`, with targets `make mutants`, `python mutants-baseline`, `python mutants` and `python mutants-weakening`. Each starts with `_skip_under_coverage_tracer`, writes the injector, and runs its target with `BASH_ENV=<injector>` in make's env.

- **Rust and Python `mutants-baseline`:** reuse `_term_group_twice`. It passes env through, so add `BASH_ENV="${INJ}"` to its `setsid env …` line through a variable defaulting to empty.
- **Python `mutants` and `mutants-weakening`:** mirror the copy-back test's hand-sent TERM flow, waiting for `exec-ready`.
- **Assertions in every test:** `[ -s "${BATS_TEST_TMPDIR}/injected" ]`, then the cleanup outcome:
  - Rust: `target/mutants-tmp` gone.
  - baseline: `${SCRATCH_T}` empty.
  - Python `mutants`: session copied back and `${SCRATCH_T}` empty.
  - weakening: at least 2 distinct pids in `injected`, both `weakening-*` scratch dirs gone and the project's `.mutants-tmp` empty. Use `_weak_setup` and `_weak_make`, with `STUB_EXEC_HANG=1`.
- **Guard count.** Raise the guard test's `-eq 3` by the number of new tests that call `_term_group_twice`.

- [ ] Write the helper and the 4 tests; run gate 1. Expect exactly 4 `not ok`; that is the RED state this task delivers.
- [ ] Commit `test: deterministic second-TERM cleanup tests (red)`.

### Task 2: on_signal in the templates; structural test

```yaml-task
id: 2
description: Replace the trap line with on_signal at the 4 template sites, fix both template comments, re-render all Makefiles, and move tests/test_mutants_cleanup_traps.py to the new line with on_signal pins, all recipes and minimum counts
role: executor
model: sonnet
tdd: required
requirements: [R1, R2, R3, R6]
acceptance:
  - cmd: 'bash -c ''out=$(bats -f "second TERM lands as cleanup starts|whole process group gets SIGTERM" tests/scripts/makefile.bats </dev/null 2>&1); printf "%s\n" "$out" | tail -10; [ "$(printf "%s\n" "$out" | grep -c "^ok ")" -eq 8 ]'''
    exit_code: 0
  - cmd: 'env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR -u GIT_INDEX_FILE ../../.venv/bin/python3 -m unittest discover -s tests -p "test_mutants_cleanup_traps.py"'
    exit_code: 0
    stderr_match: 'Ran [1-9][0-9]* tests?[\s\S]*OK'
  - cmd: 'env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR -u GIT_INDEX_FILE ../../.venv/bin/python3 -m unittest discover -s tests -p "test_crate_uniformity.py"'
    exit_code: 0
  - cmd: '../../.venv/bin/python3 scripts/render_crate_files.py --check'
    exit_code: 0
  - cmd: 'bash -c ''! grep -rn -e "route a first TERM/HUP through EXIT" -e "trap \"exit 143\" TERM" scripts/crate_templates'''
    exit_code: 0
  - cmd: '../../.venv/bin/pyright tests/test_mutants_cleanup_traps.py'
    exit_code: 0
  - cmd: 'bash -c ''PATH="$PWD/../../.venv/bin:$HOME/.local/bin:$PATH" make lint < /dev/null'''
    exit_code: 0
max_retries: 3
files_touched: [scripts/crate_templates/Makefile, scripts/crate_templates/python/Makefile, tests/test_mutants_cleanup_traps.py, amicable/amicable-rs/Makefile, collatz/collatz-rs/Makefile, descartes/descartes-rs/Makefile, e/e-rs/Makefile, factorial/factorial-rs/Makefile, fib/fib-rs/Makefile, goldbach/goldbach-rs/Makefile, perfect-numbers/perfect-numbers-rs/Makefile, pi/pi-rs/Makefile, prime/prime-rs/Makefile, sq/sq-rs/Makefile, twin-primes/twin-primes-rs/Makefile, zeta/zeta-rs/Makefile, amicable/Makefile, collatz/Makefile, descartes/Makefile, e/Makefile, factorial/Makefile, fib/Makefile, perfect-numbers/Makefile, pi/Makefile, sq/Makefile, triangle/Makefile]
depends_on: [1]
```

**Structural test first (RED).** Update `tests/test_mutants_cleanup_traps.py`:

- `TRAP_LINE` becomes the new trap line.
- Add `ON_SIGNAL_BODY`, the exact `on_signal` string, required in every checked recipe.
- `PYTHON_RECIPES` becomes `("mutants", "mutants-baseline", "mutants-diff", "mutants-diff-plan", "mutants-weakening")`.
- `trap_problems` also reports a recipe that still contains `trap "exit 143" TERM`.
- The `TestMutantsCleanupTraps` methods count checked recipes and assert at least 26 Rust (`len(RUST_RECIPES) * len(rcf.CRATES)`) and 50 Python (`len(PYTHON_RECIPES) * len(rcf.PYTHON_PROJECTS)`).
- Move the existing mutation cases in `TestTrapProblems` to the new strings, for example removing `trap "on_signal 143" TERM; `, and add one that deletes the `on_signal` definition.
- Run it and see it fail on the current templates.

**Then the templates (GREEN).**

- Replace the trap line at `scripts/crate_templates/Makefile` line 29 (`MUTANTS_SETUP`) and `scripts/crate_templates/python/Makefile` lines 49, 97 and 197.
- Each site gets the `on_signal` definition immediately before `trap cleanup EXIT;`.
- Reword the comment at Rust lines 24-25 and Python lines 41-42 to say the TERM/HUP traps call `on_signal`, which ignores further signals and runs `cleanup` before exiting.
- Run `python3 scripts/render_crate_files.py --write`.
- `git status` must show exactly the paths in `files_touched`.

- [ ] Red structural test, templates, render, all gates green, commit `fix: mutants traps call on_signal before exit`.

**Orchestrator after Task 2:** run root `PATH=… make test < /dev/null` once (expect exit 0). Then run V2 in a scratch copy of the worktree:

- For each site, put that site alone back to `trap "exit 143" TERM; trap "exit 129" HUP` without the `on_signal` definition, and re-render.
- Run the 4 new tests 10 times. Only that site's test may fail, and it must fail 10/10.
- Repeat with that site's TERM trap deleted.
- Record the counts for the PR.

### Task 3: Backlog rows

```yaml-task
id: 3
description: Docs-only Backlog edit (no behaviour, so no TDD) — remove three SIGTERM flake rows and rewrite the coverage-tracer row with the mechanism
role: executor
model: haiku
tdd: not-applicable
requirements: [R7]
acceptance:
  - cmd: 'bash -c ''! grep -nE "bats flake: process-group SIGTERM test|^\| mutants-sigterm-test-flake|Python mutants TERM-trap test is timing-dependent" docs/superpowers/README.md'''
    exit_code: 0
  - cmd: 'bash -c ''grep -n "SIGTERM tests fail under the coverage tracer" docs/superpowers/README.md | grep -q "make forwards"'''
    exit_code: 0
max_retries: 2
files_touched: [docs/superpowers/README.md]
depends_on: [2]
```

In `docs/superpowers/README.md`:

- Delete the P1 row "bats flake: process-group SIGTERM test".
- Delete the P3 row "mutants-sigterm-test-flake".
- Delete the P3 row "Python mutants TERM-trap test is timing-dependent".
- Rewrite the P3 row "SIGTERM tests fail under the coverage tracer in CI only (root cause)" to read:

```text
| SIGTERM tests fail under the coverage tracer in CI only (root cause) | Mechanism found (spec `docs/superpowers/specs/2026-11-28-mutants-term-trap-race-design.md`, CI probe math#267): the recipe shell gets the group TERM plus the TERM make forwards, and a second TERM landing as `cleanup` starts made the nested `exit 143` drop the cleanup; the recipes now call `on_signal`, which ignores further signals and cleans up before exiting, and deterministic bats tests pin it. Open: lift the `_skip_under_coverage_tracer` skip (math#212), which needs a probe under the tracer. |
```

- [ ] Edit, gates, commit `docs: close SIGTERM flake rows`.

## Orchestrator steps

1. Before Task 1: `git worktree add .worktrees/term-trap -b fix/mutants-term-trap origin/master`.
2. After Task 2: root `make test` and V2 (above). After Task 3: Phase 3 (`finishing-a-development-branch`).
3. Push; `gh pr create --draft`; watch CI.
4. V1: branch a probe from the fix branch with probe PR math#267's commits cherry-picked (`probe/sigterm-ci`). Open it as a draft, read the 12 shard summaries, and expect at least 2500 iterations with 0 failures. Close it unmerged.
5. Ready the PR once V1 holds; auto-merge lands it.
6. After merge:
   - Ask the operator to run V3 on the Mac Studio under `/bin/bash`.
   - Close math#267 and delete `probe/sigterm-ci`.
   - Mark this plan Done and clean up the worktrees.

## Non-goal check

Fresh reviewer (Opus), 2026-11-28: 3 CLEAR, 0 CONFLICT, 1 UNCLEAR.

- N1 CLEAR: `BASH_ENV` is routed through `_term_group_twice` with an empty default; no wait changes.
- N2 CLEAR: V2's 10 runs measure; nothing retries a test.
- N3 CLEAR: every skip call is kept; only the guard count rises.
- N4 UNCLEAR. The reviewer quoted: "`on_signal() { trap "" TERM HUP INT; cleanup; ... }` … sets INT to ignored inside every mutants recipe once the handler runs … holds if it means 'no INT handler', broken if 'no recipe changes INT at all'." Resolution: a spec amendment states that N4 forbids an INT trap with a non-empty action, and that `trap "" INT` inside `on_signal` (as in today's `cleanup`) is allowed. No plan change.
