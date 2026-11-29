# Cosmic-ray session helper Implementation Plan

spec: docs/superpowers/specs/2026-11-29-session-helper-and-triage-retirement-design.md
scope: PR2

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

> **Status: DONE** (math#280)

**Goal:** The three inline sqlite programs in the Python Makefile template become a tested `scripts/cosmic_ray_session.py`.

**Architecture:** One standard-library script, three subcommands. The template calls it; the ten Makefiles are re-rendered; the bats python3 stub dispatches on the subcommand and runs the real script in `STUB_INIT_SQL` mode.

**Tech Stack:** Python 3.14 `sqlite3`, GNU make, bats.

## Global Constraints

- Do not edit `scripts/cosmic_ray_prune.py`, `scripts/mutation_gate_items.py`, `scripts/cosmic_ray_shard.py`, `scripts/mutation-pr-detect.sh`.
- No new dependencies.
- The recipe's control flow, exit codes and messages do not change, other than: a missing session file is an error naming the path; `keep-jobs` refuses a `<from>` job absent from the session; the text printed on a failure that is red both before and after.
- Edit the template and run `python3 scripts/render_crate_files.py --write`; never edit one Makefile's copy.

## Verification

Unit tests, `make test`, the seeded defects of V1 and the paired real run of V2 (orchestrator steps). Edge cases: empty `<from>`, job missing only from `work_items`, oversized occurrence, missing file, non-SQLite file, missing column.

---

### Task 1: The helper

```yaml-task
id: 1
description: Add scripts/cosmic_ray_session.py with trim-job, keep-jobs and count
role: executor
model: sonnet
tdd: required
requirements: [R6, R7, R8, R9, R13]
acceptance:
  - cmd: python3 -m unittest tests.test_cosmic_ray_session
    exit_code: 0
    stderr_match: 'Ran [1-9][0-9]* tests'
  - cmd: pyright scripts/cosmic_ray_session.py tests/test_cosmic_ray_session.py
    exit_code: 0
  - cmd: make lint
    exit_code: 0
max_retries: 3
files_touched:
  - scripts/cosmic_ray_session.py
  - tests/test_cosmic_ray_session.py
depends_on: []
```

**Produces:** `cosmic_ray_session.py trim-job <session> <operator>@<occurrence>` (silent), `keep-jobs <session> <from>` (prints count), `count <session>` (prints count). Exit 0, or 1 with a stderr message.

Shape (module `main(argv) -> int`, `class SessionError(Exception)`):

```python
NEEDS = {
    "trim-job": {"mutation_specs": "job_id, operator_name, occurrence", "work_items": "job_id"},
    "keep-jobs": {"mutation_specs": "job_id", "work_items": "job_id", "work_results": "job_id"},
    "keep-jobs from": {"mutation_specs": "job_id"},
    "count": {"work_items": "1"},  # counts rows, uses no column
}
JOB_RE = re.compile(r"(.+)@([0-9]+)")  # fullmatch; greedy, so it splits at the last @
MAX_DIGITS = 18  # every 18-digit value fits an SQLite integer

def connect(path, needs, mode):  # mode "rw" or "ro"; never creates the file
    if not path.is_file():
        raise SessionError(f"{path}: no such session file")
    conn = sqlite3.connect(f"{path.resolve().as_uri()}?mode={mode}", uri=True)
    # probe: SELECT <cols> FROM <table> LIMIT 0 per entry; sqlite3.Error -> close, SessionError(f"{path}: {exc}")
```

- `trim-job`: a non-matching argument raises `JOB must be <operator>@<occurrence>, got ...`. Strip leading zeros; over `MAX_DIGITS`, or not exactly one matching spec, prints exactly `error: JOB <argument> is not a mutant of this session`. Deletes from `mutation_specs`, `work_items`.
- `keep-jobs`: read `<from>`'s spec ids read-only; if any is absent from the session's `mutation_specs` or `work_items`, raise naming how many and one id. Delete the rest from the three tables in one transaction, commit, then print the remaining `work_items` count.
- Other messages start `cosmic_ray_session: `. Wrong argument count or unknown subcommand prints usage, exit 1. Every `sqlite3.Error` becomes a message, no traceback. Close every connection.

**Tests** (one behaviour at a time; subprocess, on `tempfile` copies of `tests/fixtures/cosmic_ray/*.sqlite`; compare full rows of the three tables for "unchanged"):

- trim-job on `fib-init-a` (232 jobs) with `core/NumberReplacer@3`: 1 row in each table, that operator and occurrence; stdout empty. `@03` gives the same job. `@99999`, `@` + 20 digits, `@` + 5000 digits, duplicate spec (insert one): the exact message, exit 1, rows unchanged, no `Traceback`. `x`, `@3`, `a@`, `a@x`, `a@-1`, `a@٣`: exit 1 with message.
- keep-jobs on `crfix-exec` (23/23/23) with a `<from>` cut to 3 jobs: prints `3`, 3 rows in all three tables, the right ids. All 23: prints `23`. Empty `<from>`: prints `0`, exit 0. `fib-init-a` against `fib-init-b`: exit 1, unchanged. One job removed only from `work_items`, and only from `mutation_specs`: exit 1, unchanged.
- count: `232` on `fib-init-a`, `23` on `crfix-exec`; bytes identical afterwards.
- Each subcommand, and `<from>`: missing path (message names it, nothing created), text file, empty file, table dropped, and (not `count`) column missing: exit 1, no `Traceback`.
- keep-jobs rollback: a trigger raising on `DELETE` from `mutation_specs` leaves all three tables unchanged; same for trim-job with a trigger on `work_items`.

Commit `feat(mutation): cosmic_ray_session helper`.

### Task 2: Template, Makefiles and bats

```yaml-task
id: 2
description: Call the helper from the template, re-render, and move the bats stub and assertions to the subcommands
role: executor
model: sonnet
tdd: required
requirements: [R10, R11, R12]
acceptance:
  - cmd: "bash -c '! command grep -q \"python3 -c\" scripts/crate_templates/python/Makefile'"
    exit_code: 0
  - cmd: python3 scripts/render_crate_files.py --check
    exit_code: 0
  - cmd: "bash -c '! command grep -nE \"(grep|_assert_no_call).*(ATTACH|mutation_specs|work_items)\" tests/scripts/makefile.bats'"
    exit_code: 0
  - cmd: bats --jobs 8 -f mutants tests/scripts/makefile.bats
    exit_code: 0
    stdout_match: 'ok [0-9]+ make mutants-weakening is red without judging when keep-jobs fails'
  - cmd: python3 -m unittest tests.test_crate_uniformity
    exit_code: 0
  - cmd: make lint
    exit_code: 0
max_retries: 3
files_touched:
  - scripts/crate_templates/python/Makefile
  - tests/scripts/makefile.bats
  - pi/Makefile
  - fib/Makefile
  - sq/Makefile
  - e/Makefile
  - factorial/Makefile
  - perfect-numbers/Makefile
  - collatz/Makefile
  - amicable/Makefile
  - triangle/Makefile
  - descartes/Makefile
depends_on: [1]
```

**Consumes:** Task 1's CLI.

Template, replacing the three `python3 -c` programs in place:

```make
	    python3 ../scripts/cosmic_ray_session.py trim-job "$$SESSION" "$${WEAKENING_JOB}" || exit 64; \
	  kept="$$(python3 ../scripts/cosmic_ray_session.py keep-jobs "$$w/out/r16.sqlite" "$$w/out/pr.sqlite")" || exit 1; \
	    else planned="$$(python3 ../scripts/cosmic_ray_session.py count "$$w/out/head.sqlite")" || exit 1; fi; \
```

bats `_py_stub_setup`: `cp "${REPO_ROOT}/scripts/cosmic_ray_session.py" "${BATS_TEST_TMPDIR}/scripts/"`. In the python3 stub replace the `*ATTACH*`, `*mutation_specs*` and `*work_items*` arms with one, first after `*mutation_weakening*`:

```bash
    *cosmic_ray_session.py*)
        case "$2" in
            trim-job) [ -n "${STUB_JOB_RC}" ] && exit "${STUB_JOB_RC}" ;;
            keep-jobs) [ -n "${STUB_KEEP_RC}" ] && exit "${STUB_KEEP_RC}" ;;
            count) [ -n "${STUB_COUNT_RC}" ] && exit "${STUB_COUNT_RC}" ;;
        esac
        [ -n "${STUB_INIT_SQL}" ] && exec /usr/bin/python3 "$@"
        [ -f "$1" ] || exit 2
        case "$2" in
            keep-jobs) printf '%s\n' "${STUB_R16_N:-1}" ;;
            count) printf '7\n' ;;
        esac
        exit 0 ;;
```

- "ignore the weakening-only variables": `_assert_no_call 'cosmic_ray_session.py trim-job'`. The `JOB= trims` case: `grep -q 'cosmic_ray_session.py trim-job'`.
- Keep the stub's fixture SQL (tables) as is; only assertions over `${CALLS}` change.

New cases:

- `make mutants-weakening counts the session's jobs with the real helper`: `STUB_INIT_SQL=1`, `MUTANT_SHARD=0/2`, no `PLANNED`; status 0; output has `planned: 3 (from session)`.
- `make mutants-weakening is red without judging when keep-jobs fails`: `STUB_KEEP_RC=1`; non-zero; `_assert_no_call 'mutation_weakening.py judge'`.
- `make mutants-weakening is red without replay when count fails`: `STUB_COUNT_RC=1`, no `PLANNED`; non-zero; `_assert_no_call 'mutation_weakening.py replay'`.

Commit `refactor(mutation): call the session helper from the template`.

### Task 3: Prose

```yaml-task
id: 3
description: Name the helper in CLAUDE.md and drop the Backlog row (docs only, no behaviour to test)
role: executor
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: grep -q 'cosmic_ray_session.py' CLAUDE.md
    exit_code: 0
  - cmd: "bash -c '[ $(wc -c < CLAUDE.md) -le 30000 ]'"
    exit_code: 0
  - cmd: "bash -c '! command grep -q \"inline sqlite programs in the Python Makefile template\" docs/superpowers/README.md'"
    exit_code: 0
max_retries: 3
files_touched:
  - CLAUDE.md
  - docs/superpowers/README.md
depends_on: [2]
```

- [ ] `CLAUDE.md`, at the end of the `make mutants` line in Mutation testing (Python): ` \`scripts/cosmic_ray_session.py\` trims, cuts and counts sessions for \`mutants-weakening\`.` (about 90 bytes; PR1, merged first, frees more than 300).
- [ ] Delete the Backlog row. Commit `docs: name the session helper`.

## Orchestrator steps

1. Start from master after PR1 merges.
2. After Task 3, `make test` once; it must exit 0.
3. V1: apply each seeded defect in a scratch clone, record the named red test.
4. V2: paired real run in scratch clones of master and of the branch.
5. Draft PR; Phase 3; `gh pr ready`. `mutation-gate-items` is red by design; only the operator merges.

## Non-goal check

Run 2026-11-29: N1 CLEAR, N3 CLEAR, N2 UNCLEAR. Reviewer's quote for N2: inputs beyond the two fail-closed cases are refused, namely `a@٣`, a missing `job_id` column on `count`, and "not exactly one matching spec".

Resolution:

- `a@٣`: already red. `WEAKENING_GUARD` refuses any occurrence matching `*[!0-9]*` before the helper runs.
- Duplicate spec: already red. The inline trim requires `len(ids)==1`.
- Missing column on `count`: today's `SELECT count(*)` accepts it. Plan text before: `"count": {"work_items": "job_id"}` and "table dropped, column missing". After: `"count": {"work_items": "1"}` and "table dropped, and (not `count`) column missing". R9 requires only columns "the subcommand uses", and `count` uses none.
