# Whole Output Files in Python Implementation Plan

spec: docs/superpowers/specs/2027-01-01-whole-output-files-design.md
scope: PR2

> **Status: DONE** — merged as math#409 on 2027-01-01.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** In 11 Python programs, a run that fails or is stopped leaves the earlier result file as it was.

**Architecture:** One rendered module, `save_file.py`, gives the context manager `whole_file`, which follows the rules of `src/save.rs` of the Rust programs (ADR-0068). Each program writes inside it. `scripts/cli_contract.py` makes the write of each program fail and checks the earlier file. The mutation recipes copy the new module and first run the unchanged tests in the copy.

**Tech Stack:** Python 3.10 or later, standard library only (`fcntl`, `contextlib`); `unittest`, cosmic-ray, bats.

## Global Constraints

- The spec is the authority. Read `~/.claude/standards/python.md` and `~/.claude/standards/tdd.md` before you write.
- Work only in `.worktrees/whole-files-py`, with the main checkout's `.venv` active.
- No change to `zeta`, `clique`, `pfactor`, `triangle`, to any Rust program, or to the `--svg` file of `descartes`. No new dependency, no `fsync`, no signal handler.
- The content and the final name of every result file stay as they are. The output is opened at the same point of the run as before.
- A write that fails gives exit code 1 and one line on stderr, `Error: cannot write <name>: <reason>`, without a traceback. Ctrl-C keeps the text and the exit code that each program has for it.
- Never edit a rendered file: edit the template in `scripts/crate_templates/python/` and run `python3 scripts/render_crate_files.py --write`.
- No `# noqa`, no `# type: ignore`, no skipped test. A mutant declared equivalent in `mutants-equivalent.toml` keeps its reason; if its line moved or changed, confirm it again and say so.
- Run tests and mutants with `~/.claude/scripts/agent-box` in front.
- Exact-path staging, the two trailer lines the orchestrator gives, never a way round a hook.
- From Task 2 until Tasks 4 to 6 are done, `make test` is red in every project that is not converted. This is the failing test of those tasks.
- The operator merges this pull request: it changes the mutation recipes.

## Verification of the whole

The smoke run of every program, old and new, gives the same file. For `fib.py 3` and `pi.py`, slowed down after the full size is set: Ctrl-C while the working file is there leaves the earlier file and no working file (V3). `fib.py 3` and the Rust `fib 3` at once in one folder both succeed. A test file for `sq` that checks nothing gives a red mutation run with `save_file.py` present, and a run without the module in the copy is red before the first mutant.

---

### Task 1: The module and the renderer

```yaml-task
id: 1
description: Render save_file.py from one template into exactly the 11 projects that save a result
model: sonnet
requirements: [R14, R16]
acceptance:
  - cmd: python3 scripts/render_crate_files.py --check
    exit_code: 0
  - cmd: python3 -m unittest tests.test_save_file tests.test_crate_uniformity
    exit_code: 0
  - cmd: pyright
    exit_code: 0
  - cmd: make lint
    exit_code: 0
files_touched: [scripts/crate_templates/python/save_file.py, scripts/render_crate_files.py, tests/test_save_file.py, tests/test_crate_uniformity.py, amicable/save_file.py, collatz/save_file.py, descartes/save_file.py, e/save_file.py, factorial/save_file.py, fib/save_file.py, mertens/save_file.py, perfect-numbers/save_file.py, pi/save_file.py, primepi/save_file.py, sq/save_file.py]
depends_on: []
```

`scripts/crate_templates/python/save_file.py` and `tests/test_save_file.py` are already in the worktree. They were written and proven while planning: all tests pass, and 17 faults made by hand are each caught. Do not change them; report a fault if you find one.

- [ ] In `tests/test_crate_uniformity.py`, first: the expected Python kinds have `python/save_file.py`; `rcf.PROJECTS_OF == {"python/save_file.py": rcf.PYTHON_SAVE_PROJECTS}`; `PYTHON_SAVE_PROJECTS` is `PYTHON_PROJECTS` without `pfactor` and `triangle`; the tracked `*/save_file.py` files are exactly those of `PYTHON_SAVE_PROJECTS`; every loop over `PYTHON_KINDS` and `PYTHON_PROJECTS` uses `PROJECTS_OF.get(kind, PYTHON_PROJECTS)`. See them fail.
- [ ] `scripts/render_crate_files.py`: `PYTHON_SAVE_PROJECTS`, the kind `"python/save_file.py": "{project}/save_file.py"`, `PROJECTS_OF`, in the way of `SAVE_CRATES` and `CRATES_OF`.
- [ ] Render, run each project's `pyright` (`cd <project> && pyright`) for `sq` and `pi`.
- [ ] Commit: `feat(python): one file that saves a result whole`.

**Produces:** `from save_file import CannotWrite, whole_file`. `with whole_file(path: str, buffering: int = -1) as file:` yields a text file; `file.fileno()` is open for writing. `CannotWrite` is an `OSError` whose text is `cannot write <name>: <reason>`.

### Task 2: The harness and the loaders

```yaml-task
id: 2
description: Load programs that import save_file, and make their write fail in the harness
model: sonnet
requirements: [R17]
parallel_group: tools
acceptance:
  - cmd: python3 -m unittest tests.test_cli_contract_harness tests.test_primepi_readme
    exit_code: 0
  - cmd: pyright
    exit_code: 0
  - cmd: cd sq && python3 ../scripts/cli_contract.py sq.py
    exit_code: 1
    stdout_match: 'case 7 \(failed write\)'
files_touched: [scripts/cli_contract.py, tests/test_cli_contract_harness.py, tests/test_primepi_readme.py]
depends_on: [1]
```

- [ ] Tests first. Loading: a program in a folder with a `save_file.py` that it imports can be loaded; afterwards `sys.path` is as before and `save_file` is not in `sys.modules`, also when the program raises; two programs with different `save_file.py` files loaded one after the other each get their own. Case 7 for a Python stub: a stub that saves through the real template passes; one that writes directly fails with `the earlier out.txt was changed`; a stub without `save_file.py` beside it is not given the case; a closed-form module is not given the case.
- [ ] `_import_program` puts the program's folder first on `sys.path` for the time of the import and then takes it away and forgets `save_file`. `run_matrix` runs `_check_failed_write` when `save_file.py` is beside the module, as `run_rust_matrix` does for `src/save.rs`; share the code of the two.
- [ ] `tests/test_primepi_readme.py` loads `primepi.py` the same way: call the harness's loader if that is the smaller change.
- [ ] Update the module docstring.
- [ ] Commit: `test(python): a failed write must keep the earlier file`.

### Task 3: The mutation recipes

```yaml-task
id: 3
description: The mutation recipes copy save_file.py and run the unchanged tests in the copy first
model: sonnet
requirements: [R18]
parallel_group: recipes
acceptance:
  - cmd: bats --jobs 8 tests/scripts/makefile.bats < /dev/null
    exit_code: 0
  - cmd: python3 -m unittest tests.test_mutation_weakening_e2e tests.test_mutants_cleanup_traps
    exit_code: 0
  - cmd: python3 scripts/render_crate_files.py --check
    exit_code: 0
files_touched: [scripts/crate_templates/python/Makefile, tests/scripts/makefile.bats, tests/test_mutation_weakening_e2e.py, amicable/Makefile, collatz/Makefile, descartes/Makefile, e/Makefile, factorial/Makefile, fib/Makefile, mertens/Makefile, perfect-numbers/Makefile, pfactor/Makefile, pi/Makefile, primepi/Makefile, sq/Makefile, triangle/Makefile]
depends_on: [1]
```

- [ ] Tests first, in `makefile.bats` with the stubs that are there, or in the end-to-end test on a copy of `sq` where a stub cannot show it. (a) A project whose module imports a local file that the copy lacks: `make mutants`, `make mutants-diff` and `make mutants-weakening` are red and say so, before any mutant runs. (b) A project with `save_file.py`: the copy has it. (c) A project without it runs as before. (d) `make mutants` on a copy of `sq` whose module imports `save_file`, with a test file that checks nothing, reports survivors.
- [ ] In `MUTANTS_BODY` and `WEAKENING_BODY`: after the existing `cp`, `if [ -f save_file.py ]; then cp -- save_file.py ... || exit 1; fi`. In `MUTANTS_BODY`, after `cd` into the copy and not in `plan` mode: run `python3 -m unittest test_@MODULE@`, its output to a file; if it fails, print the file and `error: the unchanged tests fail in the copied folder; is a local file missing there?` on stderr and exit 1. A comment says why: a module that cannot be imported kills every mutant. `WEAKENING_BODY` runs its baseline in the copy already; make sure by test (a) that it is red there.
- [ ] Render.
- [ ] Commit: `fix(mutants): test the copied folder before the mutants`.

### Tasks 4 to 6: The 11 programs

The same change in each. `with open(filename, "w") as f:` becomes `with whole_file(filename) as f:`, with `buffering=` where it is there now. Where the program catches `PermissionError` for the write, it catches `CannotWrite` in its place:

```python
    except CannotWrite as err:
        print(f"Error: {err}", file=sys.stderr)
        sys.exit(1)
```

An error for another reason keeps its handler. A test that patches `builtins.open` or `os.open` for the result file uses a real cause in its place: a folder without write permission, a folder at the final name, or `/dev/full` behind a link. Each project gets tests in its test file that: a failed write gives exit 1, one line on stderr and nothing of a traceback, and keeps an earlier file; an error or Ctrl-C while it writes keeps the earlier file and leaves no working file. Each `CLAUDE.md` names `save_file.py` (rendered, edit the template), says `whole_file` where it says how the file is opened, and its table of tests is right.

For each project: see `make -C <project> test` fail in case 7, convert, see it pass. Then the mutants of the changed lines: `make -C <project> mutants-diff DIFF=<diff of the module against origin/master>`, none may survive.

### Task 4: The small programs

```yaml-task
id: 4
description: Convert amicable, collatz, fib, perfect-numbers and sq to save_file.py
model: sonnet
requirements: [R14, R15]
parallel_group: convert
acceptance:
  - cmd: for p in amicable collatz fib perfect-numbers sq; do make -C $p test coverage < /dev/null || exit 1; (cd $p && pyright) || exit 1; done
    exit_code: 0
files_touched: [amicable/amicable.py, amicable/test_amicable.py, amicable/CLAUDE.md, collatz/collatz.py, collatz/test_collatz.py, collatz/CLAUDE.md, fib/fib.py, fib/test_fib.py, fib/CLAUDE.md, perfect-numbers/perfect_numbers.py, perfect-numbers/test_perfect_numbers.py, perfect-numbers/CLAUDE.md, sq/sq.py, sq/test_sq.py, sq/CLAUDE.md]
depends_on: [2, 3]
```

- [ ] Convert each. `fib.py` has two places that write.
- [ ] Do not stage or commit; report. The orchestrator commits: `fix(python): small programs keep the earlier file`.

### Task 5: The programs with one save function

```yaml-task
id: 5
description: Convert descartes, factorial, mertens and primepi to save_file.py
model: sonnet
requirements: [R14, R15]
parallel_group: convert
acceptance:
  - cmd: for p in descartes factorial mertens primepi; do make -C $p test coverage < /dev/null || exit 1; (cd $p && pyright) || exit 1; done
    exit_code: 0
  - cmd: python3 -m unittest tests.test_mutants_equivalent tests.test_pi_e_mirror
    exit_code: 0
files_touched: [descartes/descartes.py, descartes/test_descartes.py, descartes/CLAUDE.md, descartes/mutants-equivalent.toml, factorial/factorial.py, factorial/test_factorial.py, factorial/CLAUDE.md, mertens/mertens.py, mertens/test_mertens.py, mertens/CLAUDE.md, primepi/primepi.py, primepi/test_primepi.py, primepi/CLAUDE.md, primepi/mutants-equivalent.toml]
depends_on: [2, 3]
```

- [ ] `mertens` and `primepi`: in `_save`, `except CannotWrite as err: _say(f"Error: {err}")`.
- [ ] `descartes`: the file is opened before the packing starts, and still is. `except CannotWrite as error: _fail(error, 1)`. The SVG file stays as it is. Its `CLAUDE.md` says that Ctrl-C can leave the `.txt` file empty or partial; correct that.
- [ ] Do not stage or commit; report. The orchestrator commits: `fix(python): more programs keep the earlier file`.

### Task 6: pi and e

```yaml-task
id: 6
description: Convert pi and e, which write in parallel to a file number, to save_file.py
model: sonnet
requirements: [R14, R15]
parallel_group: convert
acceptance:
  - cmd: for p in pi e; do make -C $p test coverage < /dev/null || exit 1; (cd $p && pyright) || exit 1; done
    exit_code: 0
  - cmd: python3 -m unittest tests.test_mutants_equivalent tests.test_pi_e_mirror
    exit_code: 0
files_touched: [pi/pi.py, pi/test_pi.py, pi/CLAUDE.md, pi/mutants-equivalent.toml, e/e.py, e/test_e.py, e/CLAUDE.md, e/mutants-equivalent.toml]
depends_on: [2, 3]
```

- [ ] `with whole_file(filename) as file:` and `fd = file.fileno()` take the place of `os.open`, `try` and `finally: os.close(fd)`. Everything that is written is written inside it. `_pwrite_all` stays.
- [ ] `main` gets `except CannotWrite as err: print(f"\nError: {err}", file=sys.stderr)` and exit 1, before the handler for the other errors. The new line first, because a progress line has no end.
- [ ] The tests that pin the flags and the mode of `os.open` now pin that the file has the size and the permissions of a new file.
- [ ] A test for Ctrl-C while the chunks are written: the earlier file stays, no working file is left.
- [ ] Do not stage or commit; report. The orchestrator commits: `fix(python): pi and e keep the earlier file`.

### Task 7: The manuals and the record

```yaml-task
id: 7
description: The manuals and ADR-0068 cover the Python programs
model: sonnet
requirements: [R17]
acceptance:
  - cmd: python3 -m unittest tests.test_crate_uniformity tests.test_project_readmes tests.test_primepi_readme
    exit_code: 0
  - cmd: test "$(wc -c < CLAUDE.md)" -le 30000
    exit_code: 0
  - cmd: '! git grep -nE "the Rust program writes the result to|The Rust program writes the result to|writes straight into the final file|may be left empty or partial, as" -- "*/REFERENCE.md" "*/CLAUDE.md"'
    exit_code: 0
files_touched: [docs/adr/0068-results-are-saved-whole.md, CLAUDE.md, README.md, tests/test_crate_uniformity.py, amicable/REFERENCE.md, collatz/REFERENCE.md, descartes/REFERENCE.md, e/REFERENCE.md, factorial/REFERENCE.md, fib/REFERENCE.md, mertens/REFERENCE.md, perfect-numbers/REFERENCE.md, pi/REFERENCE.md, primepi/REFERENCE.md, sq/REFERENCE.md]
depends_on: [4, 5, 6]
```

- [ ] Test first: the manual of every project in `PYTHON_SAVE_PROJECTS` says that the Python program removes its working file after Ctrl-C.
- [ ] In the 11 manuals the paragraph on the `.tmp.txt` file speaks of both programs: both write to it; after Ctrl-C the Rust program leaves it, and the next run of that size, in Python or Rust, uses it again; the Python program removes it. What a manual says about Python errors and about an overwritten, cut or lost file is brought up to date.
- [ ] ADR-0068: the Python half (one rendered module, tested in `tests/test_save_file.py`; the recipes copy it and test the copy first, and why; workers of a killed `descartes.py` keep the lock, so the next run takes the next name).
- [ ] Root `CLAUDE.md` has 3 bytes left under its limit: add `save_file.py` (11 projects) to the list of rendered Python files and pay for it in the same line. Root `README.md`: the sentence on working files covers both languages.
- [ ] Commit: `docs(python): how results are saved whole`.

## Orchestrator steps

1. Before Task 4: keep the old programs (`git archive origin/master`) for the comparison.
2. After the wave: root suites and `make test` of all projects side by side. `make mutants-diff` for the 11 projects. `make mutants` of `sq` and `pi` whole, as a check of Task 3.
3. V3 and V4; the figures go into `docs/superpowers/evidence/`.
4. `scripts/mutation-gate-items.sh <merge base> HEAD`: list each item for the operator with one sentence.
5. `finishing-a-development-branch`. Ask the operator before the push.

## Non-goal check

One fresh reviewer, plan text and non-goals only.

- N1: `CONFLICT`. "`pfactor/Makefile`" and "`triangle/Makefile`" are in the `files_touched` of Task 3, and both get the run of the unchanged tests. Resolution: an amendment of N1 in the spec. The programs do not change; the template that R18 names serves all 13 projects.
- N2 to N5: `CLEAR`.
