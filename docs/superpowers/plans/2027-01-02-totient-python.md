# totient in Python Implementation Plan

spec: docs/superpowers/specs/2027-01-02-totient-design.md
scope: PR1

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `totient/totient.py` counts the fractions in lowest terms with denominators up to 10^k for k up to 12 and gives the π of each count, and with `--walk` counts where Φ(n) leaves Sylvester's corridor up to 10^7, with a lesson, a manual and the project registered.

**Architecture:** One module. One sieve, `phis(lo, hi)`, gives φ for a range. `totient_sum(x)` is the fast way, `walk(lo, hi, before)` counts one stretch. Two functions turn them into the lines of a file. The command line around them is that of `mertens/mertens.py`.

**Tech Stack:** Python 3.15, standard library only; pytest and Hypothesis in the tests.

## Global Constraints

- Read the spec first. Its Requirements win over this plan. Read `~/.claude/standards/python.md` before writing Python.
- Work only in `.worktrees/totient`, with the main checkout's venv: `. /home/bruce/git-repos/personal/math/.venv/bin/activate`.
- No new dependency, no threads or processes, no option for a method, a single x or a single φ(n), no change to `mertens`, `pfactor` or `pi`.
- The program holds no published value of Φ. Published values are OEIS A064018 and stand in the tests and the documents only. No floating point decides a count or a printed digit.
- No text claims a law that is only counted (N4): say up to which size a count goes.
- One behaviour at a time: a failing test, the least code, the next test. Docstrings and comments in plain short English that say why.
- Every choice that changes only the speed is a function or a constant with a test of its value (R8). No loop or slice may run too far without a test that sees it: use `strict=True` in `zip`, and functions that return bounds.
- The Python tests read no other file of the repository. The whole test file runs in about ten seconds, because it runs once for every mutant.
- Never write a rendered file by hand. Edit nothing in `scripts/crate_templates/`.
- Commit with exact paths and the two trailer lines the orchestrator gives. Never `--no-verify`.

## Verification of the whole

`python3 totient/totient.py 6 --show` and `6 --walk --show` print the two files of the spec byte for byte. `python3 totient/totient.py 12 --yes` equals OEIS A064018 in all 12 rows. `make -C totient mutants` reports no survivor. Both root suites pass.

---

### Task 1: The sieve and the fast way

```yaml-task
id: 1
description: Render the project's build files and write phis(lo, hi) and totient_sum(x) with their pinned choices
role: executor
model: sonnet
tdd: required
requirements: [R6, R7, R8, R16, R17]
acceptance:
  - cmd: make -C totient lint
    exit_code: 0
  - cmd: cd totient && python3 -m pytest test_totient.py -q
    exit_code: 0
  - cmd: cd totient && pyright
    exit_code: 0
max_retries: 3
files_touched:
  - scripts/render_crate_files.py
  - .github/workflows/totient-py.yml
  - totient/Makefile
  - totient/install_deps.sh
  - totient/pyrightconfig.json
  - totient/cosmic-ray.toml
  - totient/save_file.py
  - totient/mutants-equivalent.toml
  - totient/totient.py
  - totient/test_totient.py
depends_on: []
parallel_group: wave-1
```

**Interfaces — produces:**

- `primes_up_to(limit: int) -> list[int]`; `phis(lo: int, hi: int) -> list[int]`: φ(lo) to φ(hi), for lo ≥ 1.
- `sums_up_to(u: int) -> array[int]`: type code `Q`, Φ(n) at index n, 0 at index 0, built block by block.
- `totient_sum(x: int) -> int`, `icbrt(n: int) -> int`, `sieve_limit(x: int) -> int`.
- `scores(limit: int) -> list[int]`: μ(i) at index i, 0 at index 0. `large_terms` and `small_ranges` as in `mertens.py`.
- `blocks(lo: int, hi: int) -> list[tuple[int, int]]`, first and last n of each; `BLOCK = 65_536`.

**Steps:**

- [ ] Add `totient` to `PYTHON_PROJECTS`, run `python3 scripts/render_crate_files.py --write`, add an empty `mutants-equivalent.toml` like that of `mertens`. Root tests stay red until Task 7.
- [ ] `phis`: a list of the n and a second list of what is left of each n. For each prime p up to ⌊√hi⌋ take v − v // p for the multiples of p in the first list, and divide the second one by p once for each power of p that has a multiple in the range. What is left at the end is 1 or one prime r; for a prime take v − v // r once more.
- [ ] Tests: φ by counting common factors with `math.gcd` for every n to 2,000, written in the test, against `phis(1, 2000)` and against ranges of unequal length joined together; ranges that start and end at a prime, a square of a prime and a power of 2; one single n. A second φ by trial division in the test, itself checked against the count to 2,000, for a range near 10^6.
- [ ] `sieve_limit(x) = max(isqrt(x), icbrt(x * x) // 4)`. Pin it at 1, 2, 30, 4095, 4096, 10^6, 10^11 and 10^12, among them one value on each side of the change from the root to the quarter.
- [ ] `totient_sum`, for x < 2 return x. S(y) is as in `mertens.py`, with y(y+1)/2 in place of 1:

```python
def _rest(y: int, u: int, sums: array[int]) -> int:
    """S(y): what the large terms of Sylvester's equation must add up to."""
    first_k, last_k, last_q = small_ranges(y, u)
    by_k = sum([sums[y // k] for k in range(first_k, last_k + 1)])
    by_q = sum([(y // q - y // (q + 1)) * sums[q] for q in range(1, last_q + 1)])
    return y * (y + 1) // 2 - by_k - by_q
```

- [ ] Tests: `large_terms` for x = 30, u = 9 gives (30, 1), (15, −1), (10, −1) and S of them is 382, 72, 32; `totient_sum` for every x to 2,000 against the counted φ, at squares and cubes ± 1 for roots to 60, Hypothesis to 10^6 against one list of sums by the second φ made once for the whole test class, and 10^1 to 10^9 against A064018: 32, 3044, 304192, 30397486, 3039650754, 303963552392, 30396356427242, 3039635516365908, 303963551173008414.
- [ ] Commit: `feat(totient): count the fractions the fast way`.

---

### Task 2: Measure the three ways for the lesson

```yaml-task
id: 2
description: Write the measuring program of the lesson (test every pair, sieve phi, the fast way); it checks itself and has no tests, by ADR-0066
role: executor
model: sonnet
tdd: not-applicable
requirements: [R21]
acceptance:
  - cmd: python3 docs/superpowers/evidence/readme-ways/totient.py --quick
    exit_code: 0
  - cmd: ruff check docs/superpowers/evidence/readme-ways/totient.py
    exit_code: 0
  - cmd: ruff format --check docs/superpowers/evidence/readme-ways/totient.py
    exit_code: 0
  - cmd: pyright docs/superpowers/evidence/readme-ways/totient.py
    exit_code: 0
max_retries: 3
files_touched: [docs/superpowers/evidence/readme-ways/totient.py]
depends_on: []
parallel_group: wave-1
```

**Steps:**

- [ ] Copy the shape of `docs/superpowers/evidence/readme-ways/mertens.py`: self-check, `--quick`, one process for each run, time and peak memory.
- [ ] Three ways, each written as well as a short program allows: `pairs` tests every a ≤ b with `math.gcd`; `sieve` starts with the list 0, 1, 2, … and takes v − v // p for the multiples of each prime; `fast` is the formula of the spec. Each stands alone in the file and does not import `totient.py`.
- [ ] The self-check compares the three at 10^1 to 10^3 with each other, and `sieve` with `fast` to 10^5. A full run takes sizes 10^2 to 10^4 for `pairs`, to 10^7 for `sieve`, to 10^11 for `fast`, and ends within three minutes.
- [ ] Commit: `docs(evidence): measure three ways to count fractions`.

---

### Task 3: The walk

```yaml-task
id: 3
description: Count the n of a range whose sum is below or above Sylvester's corridor, exactly, and the first of each
role: executor
model: sonnet
tdd: required
requirements: [R4, R5, R6, R8, R16, R17]
acceptance:
  - cmd: make -C totient lint
    exit_code: 0
  - cmd: cd totient && python3 -m pytest test_totient.py -q
    exit_code: 0
  - cmd: cd totient && pyright
    exit_code: 0
max_retries: 3
files_touched: [totient/totient.py, totient/test_totient.py]
depends_on: [1]
```

**Interfaces — produces:** `LINE = 103433436567137309453866477844934235306` (C of the spec); `line(n: int) -> int`, which is `LINE * n * n >> 64`; `class Side(NamedTuple)` with `count: int`, `first: int | None`; `outside(distances: list[int], start: int) -> Side`, which counts the distances below 0; `walk(lo: int, hi: int, before: int) -> tuple[int, Side, Side]` (Φ(hi), too low, too high); `joined(a: Side, b: Side) -> Side`.

**Steps:**

- [ ] For each block: the sums by `accumulate`, one list of `line(n)` for the block and one n more, the distances `(s << 64) - line(n)` for too low and `line(n + 1) - (s << 64)` for too high. Both sides are then counted by the same function.
- [ ] `outside` raises `ArithmeticError` when some distance is 65,536 or less in size. Name n in the message. An `assert` would vanish under `python3 -O`.
- [ ] Tests: `LINE` computed again in the test from π, which the test gets from Machin's formula in whole numbers; the distances 65,536, −65,536 (both raise), 65,537 and −65,537; `walk` for every stretch to 10^5 and for random lo and hi (Hypothesis, `before` from the plain sum) against a slow walk in the test that compares `Fraction(total)` with n² and (n+1)² times two fractions that enclose 3/π²; the first two exceptions 820 and 1,063, one range that ends and one that starts at each; lo = hi; the same with `BLOCK` patched to 1, 2 and 7; `BLOCK` pinned.
- [ ] Commit: `feat(totient): count where the sum leaves the corridor`.

---

### Task 4: The two files

```yaml-task
id: 4
description: Turn the results into the lines of the default file and the walk file, byte for byte as the spec shows
role: executor
model: sonnet
tdd: required
requirements: [R2, R3, R9, R18]
acceptance:
  - cmd: make -C totient lint
    exit_code: 0
  - cmd: cd totient && python3 -m pytest test_totient.py -q
    exit_code: 0
  - cmd: cd totient && pyright
    exit_code: 0
max_retries: 3
files_touched: [totient/totient.py, totient/test_totient.py]
depends_on: [3]
```

**Interfaces — produces:** `pi_text(x: int, total: int) -> str`; `table(header: tuple[str, ...], rows: list[tuple[str, ...]]) -> list[str]`; `default_lines(n: int, on_row: Callable[[int, float], None]) -> list[str]`; `walk_lines(n, on_row, fast=totient_sum) -> tuple[list[str], Side, Side]` (lines, and both sides of the whole walk); `class Disagreement(Exception)` as in `mertens.py`.

**Steps:**

- [ ] Put the two files of the spec into the tests as `EXPECTED_DEFAULT` and `EXPECTED_WALK`, copied from the spec.
- [ ] `pi_text` is `isqrt(3 * x * x * 10**36 // total)` with the point before the last 18 digits. Pin it for 10^1 to 10^6, and for a made-up total that gives zeros right after the point.
- [ ] Tests: both texts; N = 1 of each; every column as wide as its widest cell, once with the header and once with a number as the widest; no line ends in a space; `on_row` once for each k, in order; a `fast` that is one too high at k = 3 raises `Disagreement(3, 304192, 304193)`; `phis` patched to all zeros must raise `Disagreement`.
- [ ] Commit: `feat(totient): write the table and the walk`.

---

### Task 5: The command line

```yaml-task
id: 5
description: The shared CLI contract with --walk, saving, screen lines and errors
role: executor
model: sonnet
tdd: required
requirements: [R1, R9, R10, R12, R13, R14, R15]
acceptance:
  - cmd: make -C totient test
    exit_code: 0
  - cmd: make -C totient coverage
    exit_code: 0
  - cmd: python3 scripts/cli_contract.py totient/totient.py
    exit_code: 0
    stdout_match: "all cases pass"
  - cmd: bats tests/scripts/totient.bats
    exit_code: 0
max_retries: 3
files_touched: [totient/totient.py, totient/test_totient.py, tests/scripts/totient.bats]
depends_on: [4]
```

**Interfaces — produces:** `main(argv: list[str] | None = None) -> None`; `SMOKE_SIZE = 6`; `LARGE_RUN_THRESHOLD: int | None = 12`; `LIMITS` = `{"default": (12, LARGE_RUN_THRESHOLD), "walk": (7, None)}`; `needs_yes(mode: str, n: int) -> bool`.

**Steps:**

- [ ] Copy the command line of `mertens/mertens.py`. `tests/test_python_stdout_copies.py` compares some of these functions between programs: read it and keep them equal.
- [ ] Tests, one at a time, for every message of R12, R13, R14 and R15: the texts, the exit code, and that no file is written. Include 99999999999999999999 (range message, exit 1), a word, a cut-off character and the end of the input at the prompt (as `mertens`, with the name `totient.py`), N = 13 and N = 8 with `--walk`, the refusal of 12 without `--yes`, `Disagreement` (exit 3), Ctrl-C (exit 1, no file). A test of the refusal must fail fast if the run starts.
- [ ] The screen: `303,963,552,392 fractions above 0 and up to 1 have a denominator of at most 10^6` and `pi from it: 3.141592646019162847`; with `--walk` at 6 `Too low: 1,900 n up to 10^6, the first 820` and `Too high: 1,835 n up to 10^6, the first 1,063`; at 2 `Too low: no n up to 10^2` and the same for too high; at 3 `Too low: 1 n up to 10^3, the first 820` beside `Too high: no n up to 10^3`.
- [ ] `--help` shows the two texts of R15, whatever the width of the terminal: compare with white space joined. `%` and `^` need no escape, but check the output and not the source.
- [ ] `tests/scripts/totient.bats`, as `tests/scripts/mertens.bats`: no argument (2), a word (2), 13 (1), `8 --walk` (1), 12 without `--yes` (1), `--smoke --walk` (2), an unknown option (2).
- [ ] The limit of 12 is measured by the orchestrator (V1). If it finds none, this task's constants and tests change with it.
- [ ] Commit: `feat(totient): add the command line`.

---

### Task 6: The lesson, the manual and the ADR

```yaml-task
id: 6
description: Write README.md, REFERENCE.md, CLAUDE.md and ADR-0069 (documentation; the orchestrator writes the running text of the lesson)
role: executor
model: sonnet
tdd: not-applicable
requirements: [R16, R21, R23]
acceptance:
  - cmd: python3 scripts/check_project_readmes.py totient
    exit_code: 0
  - cmd: test -f docs/superpowers/evidence/readme-review/totient.md
    exit_code: 0
  - cmd: grep -q 0069 docs/adr/README.md
    exit_code: 0
max_retries: 3
files_touched:
  - totient/README.md
  - totient/REFERENCE.md
  - totient/CLAUDE.md
  - scripts/check_project_readmes.py
  - docs/superpowers/evidence/readme-review/totient.md
  - docs/adr/0069-totient-sylvesters-equation-and-exact-sides.md
  - docs/adr/README.md
depends_on: [2, 5]
```

**Steps:**

- [ ] Read ADR-0066 and the spec of the README standard. Take `mertens/README.md` and `mertens/REFERENCE.md` for the form.
- [ ] The orchestrator gives a draft of the lesson and a file of measured figures in its scratchpad. Insert the figures, check every fact against the program, the measuring program and the source notes, and report anything that does not hold. Do not smooth the text.
- [ ] `REFERENCE.md`: usage, limits, both files, messages, exit codes, the derivation of the fast way, the corridor and its exact comparison, `From math to code`, the figures and their machine, tests. Python only; say that the Rust program follows.
- [ ] Add `totient` to `PROJECTS` in the checker.
- [ ] ADR-0069: Sylvester's equation with S(y); one sieve in blocks in Python, pieces in Rust; the corridor compared in whole numbers with an assertion and no guess; no published values in the program; the walk checks itself and what this check can see. Reasons and rejected alternatives from the spec.
- [ ] Commit: `docs(totient): tell how a table disproved its author`.

---

### Task 7: Register the project

```yaml-task
id: 7
description: Add totient wherever the repository lists its Python projects, until the root suites pass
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
  - cmd: git check-ignore totient/totient_1e6.txt
    exit_code: 0
max_retries: 3
files_touched:
  - .github/workflows/mutation-testing-python.yml
  - .gitignore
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
  - tests/test_workflow_continue_on_error.py
depends_on: [6]
```

**Steps:**

- [ ] `git grep -lw triangle -- . ':!triangle' ':!docs' ':!tests/fixtures'` lists the places of a Python-only project, and `git show --stat` of the merge of math#405 those that `mertens` needed. Handle each one. Then run `CI=true make test-python` and `make test-hooks` side by side, each with `< /dev/null` and its output in a file, with a tool timeout of 600000 ms, and follow the failures. Tests that hold a count need the new count.
- [ ] A file outside `files_touched` that a failure names may be changed when the change is only the new entry or count. Say so in the report. Do not weaken a test.
- [ ] No test covers these two: `totient_1e*.txt` in `.gitignore`, and the sentence in the root `README.md` that says which Python programs need `--yes`.
- [ ] `CLAUDE.md` has 96 bytes left: `totient/` in the list of sub-projects, `totient` in the lists of module names and output files, and the count of projects with `save_file.py`. If that does not fit, stop and report; do not remove a rule.
- [ ] Commit: `chore(totient): register the project`.

---

## Orchestrator steps

1. Create `.worktrees/totient` on `feat/totient-python` from `origin/master`. Dispatch tasks 1 and 2 together, the others in order.
2. After Task 5 time both modes on `claude`, load below 4, one run at a time: the default at 9 to 12, the walk at 6 and 7, with peak memory (V1). The whole command counts. Compare all 12 rows with OEIS A064018 (V2), and the walk with the table of the spec. Fix the limit in Task 5's constants if the measurement says so.
3. Before Task 6 check the statements of V6 that are still open, run the measuring program in full, and write the lesson's running text and the figures.
4. After Task 6 give `totient/README.md` alone to a fresh reader of about grade 10, as ADR-0066 asks, and put the result in `readme-review/totient.md`.
5. After Task 7 run lint and both root suites once at the final commit, with `CI=true`, and `make -C totient mutants` in shards (V4).
6. Phase 3, then ask the operator before the push. The pull request edits workflows and the mutation gates, so the operator merges it.
7. After the merge write the plan for the Rust program: R11, R19, R20, and V1 to V5 for Rust.

## Non-goal check

One fresh reviewer, with this plan and the non-goals only, 2027-01-02: N1 CLEAR, N2 CLEAR, N3 CLEAR, N4 CLEAR. The reviewer noted that the constraints did not repeat N4, and that the texts of Task 6 are not written yet; the constraint on counted laws was added.
