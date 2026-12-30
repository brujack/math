# primepi, Python program (PR1) Implementation Plan

> **Status: DONE** (math#395, merged 2026-12-30)

spec: docs/superpowers/specs/2026-12-29-primepi-design.md
scope: PR1

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `primepi/primepi.py` counts the primes up to each power of ten by three methods, writes the table the spec defines, and its README explains why there are three methods.

**Architecture:** One module. Three pure functions return `(count, steps)`. A small layer turns them into rows and text. The command line has the shape of `amicable/amicable.py`. The Rust program is a second plan, written after this PR merges.

**Tech Stack:** Python 3.14 standard library; pytest, Hypothesis, ruff, pyright and cosmic-ray through the rendered project files.

## Global Constraints

- The spec is the authority for every string, width and number. Read its sections "The mathematics", "Design" and "Requirements" first.
- Read `~/.claude/standards/python.md` and `~/.claude/standards/tdd.md` before writing Python. One failing test, then the code for it, then the next.
- Whole-number arithmetic for counts, steps and roots. `math.isqrt` for square roots; the cube root is corrected after a floating-point guess.
- The program holds no published count (R15). They are in tests and documentation only.
- The tests in `primepi/test_primepi.py` read no other file of the repository (R16): `make mutants` runs them in a folder that holds only the module and its test.
- No new dependency (N4). No LMO, no threads (N1). No option for a single x (N2).
- Largest N: table 12, legendre 10, meissel 11, `--compare` 10. `SMOKE_SIZE = 6`.
- Work in the worktree, with `. /home/bruce/git-repos/personal/math/.venv/bin/activate` in the same command. Exact-path staging. Commit messages end with the two attribution trailers of the session.
- `make test` at the root takes about six minutes and runs only in Task 5 and by the orchestrator. The root suites are red from Task 1 until Task 5, because the project is not registered yet. This is expected.

## Verification of the whole

- `python3 primepi/primepi.py 6 --method meissel --show` prints the block of the spec's "The file" and the two lines of "The screen".
- `python3 primepi/primepi.py 8 --compare` ends with `pi(10^8) = 5,761,455 (steps: legendre 2,194,699, table 614,552, meissel 108,184)`.
- Edge cases: N = 1, the largest N of each method and one above it, `--smoke` with each other option, a closed stdout, a full disk, end of input at the prompt.
- The orchestrator does V1, V2 and V6 on `workstation`, one run at a time, and V5 with a fresh reader.

---

### Task 1: The three counting functions

```yaml-task
id: 1
description: Render the project files and write legendre, table and meissel with their tests
role: executor
model: sonnet
tdd: required
requirements: [R4, R5, R6, R7, R8]
acceptance:
  - cmd: make -C primepi lint
    exit_code: 0
  - cmd: cd primepi && python3 -m pytest test_primepi.py -q
    exit_code: 0
  - cmd: cd primepi && pyright
    exit_code: 0
max_retries: 3
files_touched:
  - scripts/render_crate_files.py
  - primepi/primepi.py
  - primepi/test_primepi.py
  - primepi/mutants-equivalent.toml
  - primepi/Makefile
  - primepi/install_deps.sh
  - primepi/pyrightconfig.json
  - primepi/cosmic-ray.toml
  - .github/workflows/primepi-py.yml
depends_on: []
```

**Interfaces:**

- Produces: `legendre(x: int) -> tuple[int, int]`, `table(x: int) -> tuple[int, int]`, `meissel(x: int) -> tuple[int, int]`, each `(count, steps)`; `icbrt(x: int) -> int`; `sieved_to(method: str, x: int) -> int`.

**Steps:**

- [ ] Add `"primepi"` to `PYTHON_PROJECTS` in `scripts/render_crate_files.py`, after `"pi"`, and run `python3 scripts/render_crate_files.py --write`. Copy `amicable/mutants-equivalent.toml` and leave it without entries until a mutant is shown to be equivalent.
- [ ] One test at a time, each seen failing first:
  - `x` = 0 and 1 give `(0, 0)`; 2, 3, 4 give counts 1, 2, 2, for each method.
  - `icbrt` at 0, 1, 7, 8, 9, 26, 27 and at `10**15 - 1`, `10**15`, `10**15 + 1`.
  - Each method equals a sieve written in the test for every x from 0 to 10,000, and at p² − 1, p², p² + 1, p³ − 1, p³, p³ + 1 for p prime up to 97.
  - The steps of R7 at 10^6, 10^7 and 10^8, for each method.
  - `table(10**10)[0]` and `meissel(10**10)[0]` are 455,052,511.
  - Hypothesis: the three counts agree for x up to 10^6.
  - `sieved_to`: `isqrt(x)` for legendre, 0 for table, `x // icbrt(x)` for meissel; at 10^6 this is 1,000, 0 and 10,000.
- [ ] The recursion that legendre and meissel share. `pi` is the list of π(n) from the sieve, `primes` the primes up to √x:

```python
def _phi(y: int, b: int, primes: list[int], pi: Sequence[int], look_up: bool) -> tuple[int, int]:
    """phi(y, b) and its steps: how many of 1..y have no prime factor among the first b."""
    rest, steps = y, 1
    for i in range(b):
        p = primes[i]
        z = y // p
        if z < p:  # This term and every later one is 1: y is at least each of the b primes.
            rest -= b - i
            break
        if look_up and z < p * p:  # Survivors of the first i primes: 1 and primes.
            rest -= pi[z] - i + 1
            steps += 1
            continue
        term, more = _phi(z, i, primes, pi, look_up)
        rest -= term
        steps += more
    return rest, steps
```

- [ ] `table` is the spec's update, larger group first, each group from the largest cell down, with `min(r, x // p**2) + max(0, r - p**2 + 1)` steps for each prime.
- [ ] Commit: `feat(primepi): count primes by legendre, table and meissel`.

---

### Task 2: Rows, files and `--compare`

```yaml-task
id: 2
description: Turn counts into the method file and the comparison file, byte for byte as the spec shows
role: executor
model: sonnet
tdd: required
requirements: [R2, R3, R12, R15, R16]
acceptance:
  - cmd: make -C primepi lint
    exit_code: 0
  - cmd: cd primepi && python3 -m pytest test_primepi.py -q
    exit_code: 0
  - cmd: cd primepi && pyright
    exit_code: 0
max_retries: 3
files_touched:
  - primepi/primepi.py
  - primepi/test_primepi.py
depends_on: [1]
```

**Interfaces:**

- Consumes: the functions of Task 1.
- Produces: `METHODS: dict[str, Callable[[int], tuple[int, int]]]` in the order legendre, table, meissel; `method_lines(n, method, on_row) -> list[str]`; `compare_lines(n, on_row, methods=METHODS) -> list[str]`, which raises `Disagreement(k, counts)`; both call `on_row(k, seconds)` after each row, where `seconds` is a dict from method name to a float.

**Steps:**

- [ ] Put the four expected files for N = 6 into the test module as text constants `EXPECTED_TABLE`, `EXPECTED_LEGENDRE`, `EXPECTED_MEISSEL` and `EXPECTED_COMPARE`. Take meissel and compare from the spec. Write the rows of table and legendre by hand from the spec's widths, with the steps of the comparison block and `sieved to` 0 for table and ⌊√x⌋ for legendre: 3, 10, 31, 100, 316, 1,000.
- [ ] Tests, one at a time: each of the four texts; N = 1 alone; the estimate and the error at 10^12 (36,191,206,825 and -3.77%); widths at N = 12 with a fake method, so that the test is quick; a fake method that returns one too many makes `compare_lines` raise `Disagreement` with k and the three counts; `on_row` is called once for each k, in order.
- [ ] Widths: `x` left in 5; `error` right in 9; `sieved to` right in 15; the rest right in 19; two spaces between; no trailing space. The estimate is `10**k / (k * 2.302585092994046)`.
- [ ] Commit: `feat(primepi): write the method and comparison tables`.

---

### Task 3: The command line

```yaml-task
id: 3
description: The shared CLI contract with --method and --compare, saving, screen lines and errors
role: executor
model: sonnet
tdd: required
requirements: [R1, R9, R11, R13, R14]
acceptance:
  - cmd: make -C primepi test
    exit_code: 0
  - cmd: make -C primepi coverage
    exit_code: 0
  - cmd: python3 scripts/cli_contract.py primepi/primepi.py
    exit_code: 0
    stdout_match: "all cases pass"
  - cmd: bats tests/scripts/primepi.bats
    exit_code: 0
  - cmd: cd primepi && pyright
    exit_code: 0
max_retries: 3
files_touched:
  - primepi/primepi.py
  - primepi/test_primepi.py
  - tests/scripts/primepi.bats
depends_on: [2]
```

**Interfaces:**

- Consumes: `method_lines`, `compare_lines`, `Disagreement`.
- Produces: `main(argv: list[str] | None = None) -> None`; `SMOKE_SIZE = 6` and `LARGE_RUN_THRESHOLD: int | None = None` at module level; `LIMITS: dict[str, tuple[int, int | None]]`, the largest N and the `--yes` limit of each method and of `compare`; `needs_yes(mode: str, n: int) -> bool`.

**Steps:**

- [ ] Copy the shape of `amicable/amicable.py`: `parse_args`, `refuse_large_run`, `save_despite_stdout`, `main(argv)`. Differences: a bad answer at the prompt exits 1 and is not asked again, and the file is saved before anything is shown.
- [ ] Tests, one at a time: the file name for each method and for `--compare`; the default is table; `--show` prints the file's lines and then the two lines of R13; without `--show` only the two lines; stderr has `10^<k>: <s> s` for each row, the three names with `--compare`, and `Elapsed: <s> s`; the range message for each mode at 0, -1 and one above its largest N, exit 1, no file; exit 2 for a word as N, an unknown method, `--compare` with `--method`, and `--smoke` with N, `--method` or `--compare`; `--smoke` runs table at 6 and ignores `--show`; the prompt text with the largest N of the mode, a bad answer, end of input; a disagreement exits 3 with the message of R12 and leaves no file; a file that cannot be written; a stdout that is closed or full after the save; a lost stderr line does not stop the run.
- [ ] `needs_yes` is tested with a limit that exists (patched) at, below and above it, and `main` refuses at a patched limit before it writes a file. All Python limits are expected to be `None`. The orchestrator confirms them (V1).
- [ ] `tests/scripts/primepi.bats`, as `tests/scripts/clique.bats`: no argument (2), a word as N (2), 13 (1), an unknown method (2), `--compare --method table` (2). Exact exit codes.
- [ ] Commit: `feat(primepi): add the command line`.

---

### Task 4: README, CLAUDE.md and ADR

```yaml-task
id: 4
description: The README that explains why there are three methods, checked by a root test, with CLAUDE.md and an ADR
role: executor
model: sonnet
tdd: required
requirements: [R18, R19, R20, R21]
acceptance:
  - cmd: python3 -m unittest tests.test_primepi_readme
    exit_code: 0
  - cmd: ruff check primepi tests scripts
    exit_code: 0
  - cmd: ruff format --check tests/test_primepi_readme.py
    exit_code: 0
  - cmd: pyright tests/test_primepi_readme.py
    exit_code: 0
max_retries: 3
files_touched:
  - primepi/README.md
  - primepi/CLAUDE.md
  - tests/test_primepi_readme.py
  - docs/adr/0064-primepi-methods-and-default.md
  - docs/adr/README.md
depends_on: [3]
```

**Steps:**

- [ ] Read the spec's "The README explains why there are three methods" and the README standard `docs/superpowers/specs/2026-12-02-project-readme-standard-design.md`. Use `zeta/README.md` for tone and form.
- [ ] `tests/test_primepi_readme.py` first, failing. It reads `primepi/README.md`, loads `primepi/primepi.py` with `importlib`, and checks against values it computes: the numbers of the π(100) example (100 − 50 − 17 − 7 − 4 = 22; S(100) = 99, 50, 34, 28, 25; the lookups at 20 and 14); the steps at 10^6 to 10^8 in the steps table; the repeats 36.2, 4.1 and 30.7 at 10^8, with its own small count of different questions at 10^6 (3,997 and 1,633) and 10^7; the order of the `###` headings under `## The mathematics`. Each check fails when its number is absent.
- [ ] Write the README. It must stand alone: a reader who has not seen the spec must be able to say why there are three methods, what each costs, which one to use for 10^6 and for 10^15, and what the steps leave out. Python has one thread; say that the Rust program follows and leave no empty column for it.
- [ ] Take times only from `/tmp/claude-1000/s/394264058191/scratchpad/primepi-times.md`, which the orchestrator writes before this task. Give no cause that it does not measure.
- [ ] ADR-0064: the default is table; meissel is the lookup rule at every level and not the form with P2; the program does not check itself against published counts; `--compare` runs on one thread. Give the reasons and the rejected alternatives of the spec.
- [ ] Commit: `docs(primepi): explain the three methods and what each trades`.

---

### Task 5: Register the project

```yaml-task
id: 5
description: Add primepi wherever the repository lists its Python projects, until the root suites pass
role: executor
model: sonnet
tdd: required
requirements: [R22]
acceptance:
  - cmd: make lint
    exit_code: 0
  - cmd: make test-python
    exit_code: 0
  - cmd: make test-hooks
    exit_code: 0
  - cmd: '[ "$(wc -c < CLAUDE.md)" -le 30000 ]'
    exit_code: 0
max_retries: 3
files_touched:
  - .github/workflows/mutation-testing-python.yml
  - .github/workflows/scripts.yml
  - .gitignore
  - AGENTS.md
  - CHANGELOG.md
  - CLAUDE.md
  - README.md
  - scripts/check_project_readmes.py
  - scripts/mutation-pr-detect.sh
  - scripts/mutation-python-cell.sh
  - scripts/pre-commit
  - scripts/pre-push
  - tests/scripts/makefile.bats
  - tests/scripts/mutation_pr_detect.bats
  - tests/scripts/mutation_python_cell.bats
  - tests/scripts/pre_push.bats
  - tests/test_crate_uniformity.py
  - tests/test_mutants_equivalent.py
  - tests/test_mutation_workflows.py
  - tests/test_python_workflow_paths.py
  - tests/test_workflow_continue_on_error.py
  - tests/test_cli_contract_harness.py
  - tests/test_tool_pins.py
depends_on: [4]
```

**Steps:**

- [ ] Commit first: several tests read `git ls-files`.
- [ ] `git grep -lw triangle -- . ':!triangle' ':!docs' ':!tests/fixtures'` lists the places of a Python-only project. Handle each one. Then run `make test-python` and `make test-hooks` side by side, each with `< /dev/null` and its output in a file, with a tool timeout of 600000 ms, and follow the failures. Tests that hold a count (`16 != 17`) need the new count.
- [ ] A file outside `files_touched` that a failure names may be changed when the change is only the new entry or count. Say so in the report. Do not weaken a test.
- [ ] `.gitignore`: `primepi_1e*.txt`, in the list of the other output files.
- [ ] `README.md`: the badge, the project table, a section as triangle has, the counts written as words, and the project's row in the coverage and mutation tables as the other Python projects have it.
- [ ] `CLAUDE.md` has 4 bytes left and needs about 45. Make room by shortening one sentence whose detail is already behind its pointer to `ai-config/docs/knowledge/math-*.md`. Name the sentence, before and after, in the report. No rule may be lost.
- [ ] Commit: `chore(primepi): register the project`.

---

## Orchestrator steps

1. Before Task 4, time the Python program on `workstation`, one run at a time: each method and `--compare` at 9, 10 and its largest N, with peak memory, and for meissel the sieve and the recursion separately. Compare every row at the largest N with OEIS A006880 (V1, V2). Write `primepi-times.md` with the machine, the date and the thread count.
2. After Task 5, run lint and both root suites once at the final commit, and `make -C primepi mutants` (V3) on `workstation` or through the PR's own gate.
3. V5: give `primepi/README.md` alone to a fresh reader with the four questions of the spec. Any wrong answer is fixed in the README.
4. V6 for the reasons that the Python figures can carry. The rest is checked in the Rust PR.
5. Phase 3, then ask the operator before the push. Registering a Python project edits the mutation gates, so the operator merges.
6. After the merge, write the plan for the Rust program (R10, R17, R23, V4) and start LMO's spec when that has merged.

## Non-goal check

Fresh reviewer, 2026-12-29: N1 CLEAR, N2 CLEAR, N3 CLEAR, N4 CLEAR. No conflict and nothing unclear.
