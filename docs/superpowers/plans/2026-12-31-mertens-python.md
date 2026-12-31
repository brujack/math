# mertens in Python Implementation Plan

spec: docs/superpowers/specs/2026-12-31-mertens-design.md
scope: PR1

> **Status: DONE** — merged as math#405 on 2026-12-31.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `mertens/mertens.py` prints M(10^k) for k up to 12, and with `--walk` the highest and lowest M(n)/√n of each power of ten up to 10^8, with a lesson, a manual and the project registered.

**Architecture:** One module. The scores come from `mobius(limit)`, M(x) from `mertens(x)` by the fast way, the extremes from `walk(lo, hi, before)`. Two functions turn them into the lines of a file. The command line around them follows the shared contract, as `primepi/primepi.py` does.

**Tech Stack:** Python 3.14, standard library only; pytest and Hypothesis in the tests.

## Global Constraints

- Read the spec first. Its Requirements win over this plan. Read `~/.claude/standards/python.md` before writing Python.
- Work only in `.worktrees/mertens`, with the main checkout's venv: `. /home/bruce/git-repos/personal/math/.venv/bin/activate`.
- No new dependency, no threads or processes, no option for a method or a single x, no change to `primepi`.
- The program holds no published value. Published values are OEIS A084237 and stand in the tests and the documents only.
- One behaviour at a time: a failing test, the least code, the next test. Docstrings and comments in plain short English that say why.
- Every choice that changes only the speed is a function or a constant with a test of its value (R6). No loop or slice may run too far without a test that sees it: use `strict=True` in `zip`, and functions that return bounds.
- The Python tests read no other file of the repository.
- Never write a rendered file by hand. Edit nothing in `scripts/crate_templates/`.
- Commit with exact paths and the two trailer lines the orchestrator gives. Never `--no-verify`.

## Verification of the whole

`python3 mertens/mertens.py 6 --show` and `6 --walk --show` print the two files of the spec byte for byte. `python3 mertens/mertens.py 12 --yes` equals OEIS A084237 in all 12 rows. `make -C mertens mutants` reports no survivor. Both root suites pass.

---

### Task 1: The scores and the fast way

```yaml-task
id: 1
description: Render the project's build files and write mobius(limit) and mertens(x) with their pinned choices
role: executor
model: sonnet
tdd: required
requirements: [R4, R5, R6, R14]
acceptance:
  - cmd: make -C mertens lint
    exit_code: 0
  - cmd: cd mertens && python3 -m pytest test_mertens.py -q
    exit_code: 0
  - cmd: cd mertens && pyright
    exit_code: 0
max_retries: 3
files_touched:
  - scripts/render_crate_files.py
  - .github/workflows/mertens-py.yml
  - mertens/Makefile
  - mertens/install_deps.sh
  - mertens/pyrightconfig.json
  - mertens/cosmic-ray.toml
  - mertens/mutants-equivalent.toml
  - mertens/mertens.py
  - mertens/test_mertens.py
depends_on: []
parallel_group: wave-1
```

**Interfaces — produces:**

- `mobius(limit: int) -> memoryview`: signed bytes; item n is the score of n; item 0 is 0.
- `mertens(x: int) -> int`, `icbrt(n: int) -> int`, `sieve_limit(x: int) -> int`.
- `large_terms(x: int, u: int, scores: memoryview) -> list[tuple[int, int]]`: (⌊x/i⌋, μ(i)) for each i with ⌊x/i⌋ > u and μ(i) ≠ 0, in order of i.
- `small_ranges(y: int, u: int) -> tuple[int, int, int]`: first k, last k, last q.

**Steps:**

- [ ] Add `mertens` to `PYTHON_PROJECTS`, run `python3 scripts/render_crate_files.py --write`, add an empty `mutants-equivalent.toml`. Root tests stay red until Task 7.
- [ ] `mobius`: start with 1 for each n ≥ 1. For primes p ≤ ⌊√limit⌋ mark the multiples from p², negate the slice of multiples with `bytes.translate`, set the multiples of p² to 0. For the primes above ⌊√limit⌋ only negate. Two loops, so that no `if` guards an empty slice.
- [ ] Tests: limits 0, 1, 2, 4; every n to 10,000 against trial division written in the test, for limit 10,000 and for limits 9, 10, 25, 26, 48, 49.
- [ ] `sieve_limit(x) = max(isqrt(x), icbrt(x * x))`. Pin 2 → 1, 3 → 2, 5 → 2, 8 → 4, 30 → 9, 1000 → 100, 10^6 → 10^4, 10^12 → 10^8.
- [ ] `mertens`, for x < 2 return x. Otherwise, with `totals = array("i", accumulate(scores))`:

```python
def small_ranges(y: int, u: int) -> tuple[int, int, int]:
    """The k that are taken one by one, first and last, and the last q taken by weight."""
    r = isqrt(y)
    return y // (u + 1) + 1, r, y // (r + 1)


def _rest(y: int, u: int, totals: array[int]) -> int:
    """S(y): what the large terms of the sum over k must add up to."""
    first_k, last_k, last_q = small_ranges(y, u)
    by_k = sum([totals[y // k] for k in range(first_k, last_k + 1)])
    ends = [y // q for q in range(1, last_q + 2)]
    weights = [a - b for a, b in pairwise(ends)]
    return 1 - by_k - sum(map(mul, weights, totals[1 : last_q + 1], strict=True))
```

- [ ] Tests: `small_ranges(30, 9)` is (4, 5, 5); `large_terms` for x = 30, u = 9 is [(30, 1), (15, -1), (10, -1)], and one case where a score is 0; `mertens` for every x to 10,000 against `accumulate`, at squares and cubes ± 1 for roots to 60, Hypothesis to 10^6, and 10^1 to 10^8 against −1, 1, 2, −23, −48, 212, 1037, 1928.
- [ ] Commit: `feat(mertens): add up the Möbius function the fast way`.

---

### Task 2: Measure the three ways for the lesson

```yaml-task
id: 2
description: Write the measuring program of the lesson (factor each number, sieve them all, the fast way); it checks itself and has no tests, by ADR-0066
role: executor
model: sonnet
tdd: not-applicable
requirements: [R18]
acceptance:
  - cmd: python3 docs/superpowers/evidence/readme-ways/mertens.py --quick
    exit_code: 0
  - cmd: ruff check docs/superpowers/evidence/readme-ways/mertens.py
    exit_code: 0
  - cmd: ruff format --check docs/superpowers/evidence/readme-ways/mertens.py
    exit_code: 0
  - cmd: pyright docs/superpowers/evidence/readme-ways/mertens.py
    exit_code: 0
max_retries: 3
files_touched: [docs/superpowers/evidence/readme-ways/mertens.py]
depends_on: []
parallel_group: wave-1
```

**Steps:**

- [ ] Copy the shape of `docs/superpowers/evidence/readme-ways/primepi.py`: self-check, `--quick`, one process for each run, time and peak memory.
- [ ] Three ways, each written as well as a short program allows: `factor` divides by 2 and the odd numbers up to the root and stops at a square; `sieve` uses one signed byte for each number and `bytes.translate`; `fast` is the formula of the spec with M(1..u) in an `array`. Each stands alone in the file and does not import `mertens.py`.
- [ ] The self-check compares the three at 10^1 to 10^5 with each other. A full run takes sizes 10^3 to 10^6 for `factor`, to 10^8 for `sieve`, to 10^11 for `fast`, and ends within three minutes.
- [ ] Commit: `docs(evidence): measure three ways to add up the Möbius function`.

---

### Task 3: The walk

```yaml-task
id: 3
description: Find the highest and lowest M(n)/sqrt(n) of a range exactly, skipping blocks that cannot matter
role: executor
model: sonnet
tdd: required
requirements: [R3, R4, R6, R14]
acceptance:
  - cmd: make -C mertens lint
    exit_code: 0
  - cmd: cd mertens && python3 -m pytest test_mertens.py -q
    exit_code: 0
  - cmd: cd mertens && pyright
    exit_code: 0
max_retries: 3
files_touched: [mertens/mertens.py, mertens/test_mertens.py]
depends_on: [1]
```

**Interfaces — produces:** `class Point(NamedTuple)` with `n: int`, `total: int`; `walk(lo: int, hi: int, before: int) -> tuple[int, Point, Point]` (M(hi), highest, lowest); `higher(a: Point, b: Point) -> bool`; `may_be_higher(total: int, best: int) -> bool`; `BLOCK = 65_536`.

**Steps:**

- [ ] `higher(a, b)` is `a.total * abs(a.total) * b.n > b.total * abs(b.total) * a.n`. Pin all nine pairs of signs, equal ratios (1 at 4 and 2 at 16) and one n apart.
- [ ] `may_be_higher(total, best)` is `total > best or best < 0`. Pin (5, 5) no, (6, 5) yes, (0, 0) no, (−1, 0) no, (−4, −3) yes. The lowest uses it with both signs turned.
- [ ] `walk` starts both records at lo, takes the totals block by block, and goes through a block only when its largest or smallest total may matter. Only `higher` decides a record. `walk` calls `mobius(hi)`.
- [ ] Tests: the stretches of the spec's table up to 10^6; every stretch to 10^5 and random lo and hi (Hypothesis, `before` from the plain sum) against a slow walk in the test that compares `Fraction(total * abs(total), n)`; ranges that start with a positive, a zero and a negative total; lo = hi; a tie, where the smaller n wins, for example two zeros as the highest; the same with `BLOCK` patched to 1, 2 and 7; `BLOCK` pinned.
- [ ] Commit: `feat(mertens): find how close the total comes to the root`.

---

### Task 4: The two files

```yaml-task
id: 4
description: Turn the results into the lines of the default file and the walk file, byte for byte as the spec shows
role: executor
model: sonnet
tdd: required
requirements: [R2, R7, R13, R15]
acceptance:
  - cmd: make -C mertens lint
    exit_code: 0
  - cmd: cd mertens && python3 -m pytest test_mertens.py -q
    exit_code: 0
  - cmd: cd mertens && pyright
    exit_code: 0
max_retries: 3
files_touched: [mertens/mertens.py, mertens/test_mertens.py]
depends_on: [3]
```

**Interfaces — produces:** `default_lines(n: int, on_row: Callable[[int, float], None]) -> list[str]`; `walk_lines(n, on_row, fast=mertens) -> tuple[list[str], int, Point, Point]` (lines, M(10^n), highest and lowest of the last stretch); `class Disagreement(Exception)` with `k`, `walked`, `fast`; `ratio_text(total: int, n: int) -> str`.

**Steps:**

- [ ] Put the two files of the spec into the tests as `EXPECTED_DEFAULT` and `EXPECTED_WALK`, copied from the spec.
- [ ] Tests: both texts; N = 1 of each; widths at N = 12 with a fake `mertens` and a total of −999,999,999; `ratio_text` is `f"{total / math.sqrt(n):.6f}"` with 0 and a negative; `on_row` once for each k, in order; a `fast` that is one too high at k = 3 raises `Disagreement(3, 2, 3)`; the walk starts from the literal 1, shown with a `mobius` patched to all zeros, which must raise `Disagreement`.
- [ ] Commit: `feat(mertens): write the table and the walk`.

---

### Task 5: The command line

```yaml-task
id: 5
description: The shared CLI contract with --walk, saving, screen lines and errors
role: executor
model: sonnet
tdd: required
requirements: [R1, R7, R8, R10, R11, R12]
acceptance:
  - cmd: make -C mertens test
    exit_code: 0
  - cmd: make -C mertens coverage
    exit_code: 0
  - cmd: python3 scripts/cli_contract.py mertens/mertens.py
    exit_code: 0
    stdout_match: "all cases pass"
  - cmd: bats tests/scripts/mertens.bats
    exit_code: 0
max_retries: 3
files_touched: [mertens/mertens.py, mertens/test_mertens.py, tests/scripts/mertens.bats]
depends_on: [4]
```

**Interfaces — produces:** `main(argv: list[str] | None = None) -> None`; `SMOKE_SIZE = 6`; `LARGE_RUN_THRESHOLD: int | None = 12`; `LIMITS` = `{"default": (12, LARGE_RUN_THRESHOLD), "walk": (8, None)}`; `needs_yes(mode: str, n: int) -> bool`.

**Steps:**

- [ ] Copy the command line of `primepi/primepi.py`: `parse_args`, `ask_size`, `check_range`, `needs_yes`, saving before showing, `_KeepFirstError`, the lost progress line, Ctrl-C. `tests/test_python_stdout_copies.py` compares some of these functions between programs: read it and keep them equal. Leave out all that serves `--method`.
- [ ] Tests, one at a time, for every message of R10, R11 and R12: the texts, the exit code, and that no file is written. Include 99999999999999999999 (range message, exit 1), a word at the prompt (as `primepi`), N = 13 and N = 9 with `--walk`, the refusal of 12 without `--yes`, `Disagreement` (exit 3), Ctrl-C (exit 1, no file). A test of the refusal must fail fast if the run starts.
- [ ] The line after a walk has commas and the plain signs `<` and `<=`: `For 10^5 < n <= 10^6, M(n)/sqrt(n) goes from -0.432571 (n = 355,733) to 0.437776 (n = 300,551)`.
- [ ] `tests/scripts/mertens.bats`, as `tests/scripts/primepi.bats`: no argument (2), a word (2), 13 (1), `9 --walk` (1), 12 without `--yes` (1), `--smoke --walk` (2), an unknown option (2).
- [ ] The limit of 12 is measured by the orchestrator (V1). If it finds none, this task's constants and tests change with it.
- [ ] Commit: `feat(mertens): add the command line`.

---

### Task 6: The lesson, the manual and the ADR

```yaml-task
id: 6
description: Write README.md, REFERENCE.md, CLAUDE.md and ADR-0067 (documentation; the orchestrator writes the running text of the lesson)
role: executor
model: sonnet
tdd: not-applicable
requirements: [R13, R18, R20]
acceptance:
  - cmd: python3 scripts/check_project_readmes.py mertens
    exit_code: 0
  - cmd: test -f docs/superpowers/evidence/readme-review/mertens.md
    exit_code: 0
  - cmd: grep -q 0067 docs/adr/README.md
    exit_code: 0
max_retries: 3
files_touched:
  - mertens/README.md
  - mertens/REFERENCE.md
  - mertens/CLAUDE.md
  - scripts/check_project_readmes.py
  - docs/superpowers/evidence/readme-review/mertens.md
  - docs/adr/0067-mertens-one-sum-and-a-sieve-in-pieces.md
  - docs/adr/README.md
depends_on: [2, 5]
```

**Steps:**

- [ ] Read ADR-0066 and the spec of the README standard. Take `primepi/README.md` and `primepi/REFERENCE.md` for the form.
- [ ] The orchestrator gives a draft of the lesson and a file of measured figures in its scratchpad. Insert the figures, check every fact against the program, the measuring program and the source notes, and report anything that does not hold. Do not smooth the text.
- [ ] `REFERENCE.md`: usage, limits, both files, messages, exit codes, the derivation of the fast way, `From math to code`, the figures and their machine, tests. Python only; say that the Rust program follows.
- [ ] Add `mertens` to `PROJECTS` in the checker.
- [ ] ADR-0067: one sum with S(y); a sieve in pieces in Rust and a table in Python; the pairs (i, k) above √x; no published values in the program; the walk checks itself. Reasons and rejected alternatives from the spec.
- [ ] Commit: `docs(mertens): tell how a true-looking claim fell`.

---

### Task 7: Register the project

```yaml-task
id: 7
description: Add mertens wherever the repository lists its Python projects, until the root suites pass
role: executor
model: sonnet
tdd: required
requirements: [R19]
acceptance:
  - cmd: make lint
    exit_code: 0
  - cmd: make test-python
    exit_code: 0
  - cmd: make test-hooks
    exit_code: 0
  - cmd: '[ "$(wc -c < CLAUDE.md)" -le 30000 ]'
    exit_code: 0
  - cmd: git check-ignore mertens/mertens_1e6.txt
    exit_code: 0
max_retries: 3
files_touched:
  - .github/workflows/mutation-testing-python.yml
  - .gitignore
  - .snyk-files
  - AGENTS.md
  - CLAUDE.md
  - README.md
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
  - tests/test_python_stdout_copies.py
  - tests/test_python_workflow_paths.py
  - tests/test_snyk_file_touch.py
  - tests/test_workflow_continue_on_error.py
depends_on: [6]
```

**Steps:**

- [ ] `git grep -lw triangle -- . ':!triangle' ':!docs' ':!tests/fixtures'` lists the places of a Python-only project. Handle each one. Then run `make test-python` and `make test-hooks` side by side, each with `< /dev/null` and its output in a file, with a tool timeout of 600000 ms, and follow the failures. Tests that hold a count need the new count.
- [ ] A file outside `files_touched` that a failure names may be changed when the change is only the new entry or count. Say so in the report. Do not weaken a test.
- [ ] No test covers these two: `mertens_1e*.txt` in `.gitignore`, and the sentence in the root `README.md` that says which Python programs need `--yes`.
- [ ] `CLAUDE.md` has 1 byte left and needs about 40: `mertens/` in the list of sub-projects, `mertens` in the list of module names and in the list of output files. Pay with the two lines `Guidance for Claude in this repository.` and `Mathematical tools.` and their empty lines, 62 bytes. Neither holds a rule and no test reads them.
- [ ] Commit: `chore(mertens): register the project`.

---

## Orchestrator steps

1. Create `.worktrees/mertens` on `feat/mertens-python` from `origin/master`. Dispatch tasks 1 and 2 together, the others in order.
2. After Task 5 time both modes on `claude`, load below 4, one run at a time: the default at 9 to 12, the walk at 7 and 8, with peak memory (V1). The whole command counts. Compare all 12 rows with OEIS A084237 (V2). Fix the limit in Task 5's constants if the measurement says so.
3. Before Task 6 check every historical statement against its source (V6), run the measuring program in full, and write the lesson's running text and the figures.
4. After Task 6 give `mertens/README.md` alone to a fresh reader of about grade 10, as ADR-0066 asks, and put the result in `readme-review/mertens.md`.
5. After Task 7 run lint and both root suites once at the final commit, and `make -C mertens mutants` in shards (V4).
6. Phase 3, then ask the operator before the push. The pull request edits the mutation gates and `.snyk-files`, so the operator merges it.
7. After the merge write the plan for the Rust program: R9, R16, R17, and V1 to V5 for Rust.

## Non-goal check

Fresh reviewer, 2026-12-31: N1 CLEAR, N2 CLEAR, N3 CLEAR. N4 UNCLEAR, quoting Task 2, "one process for each run": the non-goal did not say whether it covers the measuring program. Resolved by an amendment of the spec: N4 is about the program `mertens.py`. The plan did not change.
