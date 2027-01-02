# The Command Line Without Usable Input

> **Status: DONE** — merged as math#410 on 2027-01-02.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** No program ends in a traceback because its standard input is closed or the answer at its prompt is not text, and `make test` checks this, and the prompt at a real terminal, for every program.

**Approved:** 2027-01-01, operator: "yes" (first of three pull requests for the small faults of the Backlog).

**Architecture:** `scripts/cli_contract.py` gets three cases for Python and Rust programs alike. The Python programs get the fix where they look at standard input and where they read the answer. The Rust programs already behave; the cases show it.

**Tech Stack:** Python standard library (`pty`, `os`), no new dependency.

## Measured on master, 2027-01-01

- Started with `<&-` and no arguments: a traceback (`'NoneType' object has no attribute 'isatty'`) in 12 of the 13 Python programs, all but `pfactor`.
- The bytes `FF FE` at the prompt, with strict decoding (the default up to Python 3.14 in a UTF-8 locale): a traceback in `amicable`, `descartes`, `mertens`, `primepi` and `triangle`; in `e`, `factorial` and `pi` the run ends with the text of the decoding error.
- No test of any program uses a real terminal.

## Behaviour

- **Standard input is closed** and no size is given: the same as when it is not a terminal, that is the usage line and exit 2. With a size, nothing changes.
- **An answer that is not text** is an unusable answer. It gets a one-line message, and what follows is what follows any other unusable answer in that program: it asks again, or it ends with exit 1. At a yes-or-no question it reads as no, as the end of the input does.
- **The end of the input at a terminal** stays as it is: exit 1 and `no input; pass ... as an argument`.

## Global Constraints

- Read `~/.claude/standards/python.md` and `~/.claude/standards/tdd.md` before you write. Tests first.
- Work only in `.worktrees/cli-input`, with the main checkout's `.venv` active.
- No change to a Rust program, to a rendered file, to the mutation recipes or to another text or exit code of a program.
- No `# noqa`, no `# type: ignore`, no skipped test, no equivalent mutant.
- Run tests and mutants with `~/.claude/scripts/agent-box` in front. Exact-path staging, never a way round a hook.

---

### Task 1: The harness

```yaml-task
id: 1
description: Three cases in cli_contract.py for closed standard input, a terminal without an answer and an answer that is not text
model: sonnet
acceptance:
  - cmd: python3 -m unittest tests.test_cli_contract_harness
    exit_code: 0
  - cmd: pyright
    exit_code: 0
  - cmd: make lint
    exit_code: 0
  - cmd: cd sq && python3 ../scripts/cli_contract.py sq.py
    exit_code: 1
    stdout_match: 'case 8 \(closed stdin\)'
files_touched: [scripts/cli_contract.py, tests/test_cli_contract_harness.py, tests/fixtures/cli_contract/conforming.py, tests/fixtures/cli_contract/conforming_no_threshold.py, tests/fixtures/cli_contract/closed_form_ok.py]
depends_on: []
```

- [ ] **Case 8, `closed stdin`**, for a program with a size and for a closed-form one: no arguments, file number 0 closed. A small process closes it and then becomes the program, as `_ONE_BYTE_FILES` does. Exit 2, and no `Traceback` and no `panicked` on stderr.
- [ ] **Case 9, `terminal, no answer`**, for a program with a size: no arguments, standard input is the slave side of a `pty`, the end of the input (`\x04`) is typed. Standard output and standard error stay pipes. Exit 1, something on stdout (the prompt), `no input; pass` on stderr, no file written, no traceback.
- [ ] **Case 10, `terminal, not text`**: the same with `\xff\xfe\n\x04` typed. Exit 1, no traceback, no file written. The Python programs run with `PYTHONIOENCODING=utf-8:strict` in this case, because Python 3.15 decodes leniently by default and would hide the fault. A program that is not ASCII-safe there must not fail for its own output; say so if one does.
- [ ] The end of the master side stays open until the program has ended. A program that does not end is stopped at the case's timeout, with its group, as in `run_case`. Share the code that waits, kills and reads with `run_case`; keep functions short.
- [ ] Tests with stubs, each broken in one way per rule above; the conforming stubs pass. All old cases keep their numbers.
- [ ] Run the new cases over all 17 Rust crates (`make -C <crate> test` is not needed: `python3 scripts/cli_contract.py --rust <crate dir>`) and report the result of each. A Rust program that fails is a finding, not yours to fix.
- [ ] Commit: `test(contract): closed input, a real terminal, an answer that is not text`.

### Task 2: The Python programs

```yaml-task
id: 2
description: Twelve programs answer closed input and an answer that is not text without a traceback
model: sonnet
acceptance:
  - cmd: for p in amicable collatz descartes e factorial fib mertens perfect-numbers pfactor pi primepi sq triangle; do make -C $p test coverage < /dev/null || exit 1; (cd $p && pyright) || exit 1; done
    exit_code: 0
  - cmd: python3 -m unittest tests.test_mutants_equivalent tests.test_pi_e_mirror tests.test_primepi_readme tests.test_project_readmes
    exit_code: 0
files_touched: [amicable/amicable.py, amicable/test_amicable.py, amicable/CLAUDE.md, collatz/collatz.py, collatz/test_collatz.py, collatz/CLAUDE.md, descartes/descartes.py, descartes/test_descartes.py, descartes/CLAUDE.md, descartes/mutants-equivalent.toml, e/e.py, e/test_e.py, e/CLAUDE.md, e/mutants-equivalent.toml, factorial/factorial.py, factorial/test_factorial.py, factorial/CLAUDE.md, fib/fib.py, fib/test_fib.py, fib/CLAUDE.md, mertens/mertens.py, mertens/test_mertens.py, mertens/CLAUDE.md, perfect-numbers/perfect_numbers.py, perfect-numbers/test_perfect_numbers.py, perfect-numbers/CLAUDE.md, pi/pi.py, pi/test_pi.py, pi/CLAUDE.md, pi/mutants-equivalent.toml, primepi/primepi.py, primepi/test_primepi.py, primepi/CLAUDE.md, primepi/mutants-equivalent.toml, sq/sq.py, sq/test_sq.py, sq/CLAUDE.md, triangle/triangle.py, triangle/test_triangle.py, triangle/CLAUDE.md, triangle/mutants-equivalent.toml]
depends_on: [1]
```

- [ ] `sys.stdin is None or not sys.stdin.isatty()` in the 12 programs, in the same form in each.
- [ ] `amicable`, `descartes`, `e`, `factorial`, `mertens`, `pi`, `primepi`, `triangle`: `except UnicodeDecodeError` where the answer is read, with the message `Invalid input: the answer is not text.` on the stream that the program uses for an answer that is no number, then what follows such an answer there. `collatz`, `fib`, `perfect-numbers` and `sq` read inside `except ValueError` and already ask again.
- [ ] The yes-or-no questions of `e`, `fib` and `pi`: such an answer reads as no.
- [ ] Each change has a test in the project's test file. `triangle` has no terminal case in the harness, so its own tests cover its prompts.
- [ ] `mutants-diff` for each project, with a diff made by `git -C <p> diff --relative origin/master -- <m>.py`: none survives. An entry of `mutants-equivalent.toml` whose line moved is confirmed again.
- [ ] Commit: `fix(python): no traceback without usable input`.

### Task 3: The record

```yaml-task
id: 3
description: The two ADRs on the contract name the new cases, the Backlog loses two rows (docs-only, no behavior change)
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: python3 -m unittest tests.test_project_readmes tests.test_crate_uniformity
    exit_code: 0
files_touched: [docs/adr/0030-one-cli-contract-for-the-python-programs.md, docs/adr/0058-one-cli-contract-for-the-rust-programs.md, docs/superpowers/README.md, README.md, amicable/REFERENCE.md, collatz/REFERENCE.md, descartes/REFERENCE.md, e/REFERENCE.md, factorial/REFERENCE.md, fib/REFERENCE.md, mertens/REFERENCE.md, perfect-numbers/REFERENCE.md, pi/REFERENCE.md, primepi/REFERENCE.md, sq/REFERENCE.md, triangle/REFERENCE.md]
depends_on: [2]
```

- [ ] A dated note in each ADR. The Backlog rows "Rare faults of the shared Python command line" and "`main` with a terminal is not tested (mertens-rs)" go. A manual changes only where a sentence is untrue now.
- [ ] Commit: `docs(contract): programs without usable input`.
